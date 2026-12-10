"""gismaps.themes.core: what the "World in motion" topics share.

* ``fetch``         one door for every download: cached in ``gismaps_work/themes``, never without a free-space check
* ``resolve_place`` a country, a point with a span, a named region or the world -> one map box
* ``fit_grid``      a pixel grid (``gismaps.styles.common.MapGrid``) that holds the box inside a given rectangle
* frame furniture   title, the big clock, the counter, bar and line charts with a playhead, colour bars, notes, credits
* ``Scene``         the base class of a topic: ``draw(position, path, scale)`` makes one frame
* ``run``           poster, video and GIF of a scene, the frames rendered by a few worker processes, and the JSON record
                    of the parameters next to the media (so every picture can be made again)

Every frame is 1920 x 1080 design pixels: the map on the left, a side panel on the right. The clock is shown twice on
purpose (the big date and the playhead of the chart): one clock, two readings.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import textwrap
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np

from .native_look import col as _nl_col

from .. import boundaries as B
from ..styles import common as C

W, H = 1920, 1080
MAP = (36, 150, 1236, 894)                    # the map rectangle: x, y, width, height (design pixels)
SIDE = (1312, 150, 572, 894)                  # the side panel
UA = {"User-Agent": "gismaps-tutorials/0.1"}
GITHUB = "https://github.com/shammun/gis-map-tutorials"
PIP = f'pip install "gismaps[themes] @ git+{GITHUB}"'
OUTPUTS = ("poster", "gif", "video")
AUTHOR = "Shammunul Islam"                    # the default of the credit line "Map created by ..."
AUTHOR_PARAM = dict(default=AUTHOR, help='the credit line "Map created by <name>" on every frame; "" or none = no line (--no-author)')

REGIONS = {                                   # name -> (west, east, south, north)
    "world": (-180.0, 180.0, -58.0, 84.0),
    "africa": (-20.0, 53.0, -36.0, 38.0),
    "europe": (-12.0, 42.0, 34.0, 72.0),
    "asia": (40.0, 150.0, -11.0, 56.0),
    "south_asia": (59.0, 101.0, 3.0, 40.0),
    "southeast_asia": (90.0, 142.0, -12.0, 29.0),
    "east_asia": (72.0, 147.0, 17.0, 55.0),
    "middle_east": (24.0, 65.0, 11.0, 43.0),
    "north_america": (-135.0, -55.0, 10.0, 66.0),
    "south_america": (-84.0, -32.0, -56.0, 14.0),
    "americas": (-130.0, -30.0, -56.0, 62.0),
    "oceania": (108.0, 180.0, -48.0, 2.0),
    "pacific_rim": (90.0, 300.0, -60.0, 66.0),
}
REGION_NAMES = {"world": "The world", "africa": "Africa", "europe": "Europe", "asia": "Asia", "south_asia": "South Asia",
                "southeast_asia": "South-East Asia", "east_asia": "East Asia", "middle_east": "The Middle East",
                "north_america": "North America", "south_america": "South America", "americas": "The Americas",
                "oceania": "Australia and Oceania", "pacific_rim": "The Pacific rim"}


# ---------------------------------------------------------------------------------------------------- folders, downloads
def work() -> Path:
    """The cache folder of the themes (``$GISMAPS_WORK/themes``, default ``./gismaps_work/themes``)."""
    p = Path(os.environ.get("GISMAPS_WORK", "gismaps_work")) / "themes"
    p.mkdir(parents=True, exist_ok=True)
    return p


def disk_check(need_bytes: float, what: str, folder: Path | None = None) -> None:
    """Stop before a download that would leave too little free space.

    The floor is ``$GISMAPS_MIN_FREE_GB`` (default 2 GB) on the drive of the cache. If ``$GISMAPS_DISK_GUARD`` names a
    guard script, it is asked too (``python <script> --need <n>MB --what <text>``; a non-zero exit stops the download).
    """
    folder = folder or work()
    free = shutil.disk_usage(folder).free
    floor = float(os.environ.get("GISMAPS_MIN_FREE_GB", "2")) * 1024**3
    if free - need_bytes < floor:
        raise OSError(f"not enough free space for {what}: {free / 1e9:.1f} GB free, {need_bytes / 1e9:.2f} GB needed, "
                      f"{floor / 1e9:.1f} GB must stay free")
    guard = os.environ.get("GISMAPS_DISK_GUARD")
    if guard and need_bytes >= 20e6:                     # (small files only meet the floor above)
        r = subprocess.run([sys.executable, guard, "--need", f"{max(1, int(need_bytes / 1e6))}MB", "--what", what],
                           capture_output=True, text=True)
        if r.returncode:
            raise OSError(f"the disk guard refused {what}: {(r.stdout + r.stderr).strip()[-300:]}")


def fetch(url: str, name: str, need_mb: float = 5.0, what: str | None = None, log=print, timeout: float = 300, tries: int = 3) -> Path:
    """Download ``url`` once into the cache as ``name`` (sub-folders allowed) and return the path."""
    p = work() / name
    if p.is_file() and p.stat().st_size > 0:
        return p
    p.parent.mkdir(parents=True, exist_ok=True)
    disk_check(need_mb * 1e6, what or name, p.parent)
    tmp = p.with_name(p.name + ".part")
    err = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp, "wb") as f:
                shutil.copyfileobj(resp, f, 1 << 20)
                want = resp.headers.get("Content-Length")
            if want and want.isdigit() and tmp.stat().st_size != int(want):      # (a connection that closed early)
                raise OSError(f"incomplete download: {tmp.stat().st_size} of {want} bytes")
            tmp.replace(p)
            log(f"downloaded {what or name} ({p.stat().st_size / 1e6:.1f} MB)")
            return p
        except Exception as e:  # noqa: BLE001  (try again, then say what failed)
            err = e
            tmp.unlink(missing_ok=True)
            if getattr(e, "code", None) == 404:
                break
            time.sleep(2 + 4 * k)
    raise OSError(f"could not download {what or name} from {url} ({err})")


def month_key() -> str:
    """This month as "YYYY-MM": the cache key of tables that grow (a table read this month is used again this month,
    never an older one for "latest")."""
    return time.strftime("%Y-%m")


def latest_years(years) -> str:
    """The years of a ready-made map with the end replaced by "latest" ("1990-2023" -> "1990-latest")."""
    import re

    ys = re.findall(r"\d{4}", str(years or ""))
    return f"{ys[0]}-latest" if ys else "latest"


def fetch_json(url: str, name: str, need_mb: float = 2.0, what: str | None = None, log=print):
    return json.loads(fetch(url, name, need_mb, what, log).read_text(encoding="utf-8"))


def shipped(name: str, log=print) -> Path | None:
    """A reduced input that ships with the repository (``data/themes/<name>``): from disk, else downloaded from the
    repository; ``None`` if it is in neither place."""
    from .. import data as D

    try:
        return D.path("themes", name, log=log)
    except FileNotFoundError:
        return None


# ------------------------------------------------------------------------------------------------------------- places
def parse_point(text) -> tuple[float, float] | None:
    """"23.7, 90.4" -> (23.7, 90.4) (latitude first); "" -> None."""
    if text is None or isinstance(text, (tuple, list)):
        return None if text is None else (float(text[0]), float(text[1]))
    t = str(text).replace(";", ",").strip()
    if not t:
        return None
    parts = [v for v in t.split(",") if v.strip()]
    if len(parts) != 2:
        raise ValueError(f"a point must look like 23.7, 90.4 (latitude first); got {text!r}")
    lat, lon = float(parts[0]), float(parts[1])
    if not (-90 <= lat <= 90 and -180 <= lon <= 360):
        raise ValueError(f"a point is latitude (-90 to 90), then longitude (-180 to 180); got {text!r}")
    return lat, ((lon + 180) % 360) - 180


def parse_years(text, lo: int, hi: int) -> tuple[int, int]:
    """"1990-2023" or "2007" or (1990, 2023) -> (first, last), clipped to lo..hi. "1990-latest" (or "1990-now")
    ends at ``hi``, the newest year the data hold, found when the map is made."""
    import re

    if isinstance(text, (tuple, list)):
        ys = [int(v) for v in text]
        latest = False
    else:
        ys = [int(v) for v in re.findall(r"\d{4}", str(text or ""))]
        latest = bool(re.search(r"latest|now", str(text or ""), re.I))
    if not ys:
        return lo, hi
    if latest and len(ys) == 1:
        return max(lo, min(ys[0], hi)), hi
    a, b = (ys[0], ys[0]) if len(ys) == 1 else (ys[0], ys[1])
    if a > b:
        a, b = b, a
    return max(lo, a), min(hi, b)


def slug(text: str) -> str:
    import re
    import unicodedata

    t = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_") or "map"


@lru_cache(maxsize=2)
def countries(resolution: str = "50m") -> list[dict]:
    """Natural Earth countries: iso (ADM0_A3), the World Bank code (WB_A3), name, geometry."""
    out = []
    for r in B._shapes(resolution, "cultural", "admin_0_countries").records():
        a = r.attributes
        out.append(dict(iso=a["ADM0_A3"], wb=a.get("WB_A3") or a["ADM0_A3"], iso_a3=a.get("ISO_A3_EH") or a.get("ISO_A3") or a["ADM0_A3"],
                        name=a["NAME_LONG"], short=a.get("NAME") or a["NAME_LONG"], continent=a.get("CONTINENT", ""),
                        pop=float(a.get("POP_EST") or 0), geom=r.geometry))
    return out


def country(place) -> dict:
    """The Natural Earth country for a name, an ISO code or a (lat, lon) point; ValueError with a hint if none."""
    hit = B.country_code(place)
    if not hit:
        import difflib

        near = difflib.get_close_matches(str(place), [c["name"] for c in countries()], 3, 0.5)
        raise ValueError(f"no country named {place!r}" + (f"; did you mean {', '.join(near)}?" if near else ""))
    return next(c for c in countries() if c["iso"] == hit[0])


def main_box(geom, keep: float = 0.08, pad: float = 0.06, min_span: float = 1.2) -> tuple[float, float, float, float]:
    """(west, east, south, north) of the main part of a country: the polygons at least ``keep`` times as large as the
    largest one (so far-away islands do not shrink the map), with a margin."""
    polys = list(getattr(geom, "geoms", [geom]))
    big = max(p.area for p in polys)
    keepers = [p for p in polys if p.area >= keep * big]
    w, s = min(p.bounds[0] for p in keepers), min(p.bounds[1] for p in keepers)
    e, n = max(p.bounds[2] for p in keepers), max(p.bounds[3] for p in keepers)
    dx, dy = max(e - w, min_span) * pad, max(n - s, min_span) * pad
    cx, cy = (w + e) / 2, (s + n) / 2
    hx, hy = max(e - w, min_span) / 2 + dx, max(n - s, min_span) / 2 + dy
    return cx - hx, cx + hx, max(cy - hy, -89.0), min(cy + hy, 89.0)


def point_box(lat: float, lon: float, span: float = 20.0) -> tuple[float, float, float, float]:
    """A box ``span`` degrees tall round a point, 1.38 times as wide on the ground as it is tall."""
    half = span / 2
    hx = min(half * 1.38 / max(np.cos(np.radians(min(abs(lat), 75.0))), 0.2), 179.0)
    return lon - hx, lon + hx, max(lat - half, -89.0), min(lat + half, 89.0)


def resolve_place(country_name=None, point=None, span: float = 20.0, region=None, default: str = "world") -> dict:
    """One place for a map. Order: a point (with ``span`` degrees), a country, a named region, else ``default``.

    Returns dict(kind, name, box=(west, east, south, north), iso, key): ``iso`` is the country's code for a country
    map (or the country that holds the point), else None; ``key`` is a short word for file names."""
    pt = parse_point(point)
    if pt is not None:
        hit = B.country_at(*pt)
        return dict(kind="point", name=f"{abs(pt[0]):.1f}°{'N' if pt[0] >= 0 else 'S'}, {abs(pt[1]):.1f}°{'E' if pt[1] >= 0 else 'W'}",
                    box=point_box(pt[0], pt[1], float(span)), iso=hit[0] if hit else None, point=pt,
                    key=f"{pt[0]:.1f}_{pt[1]:.1f}".replace("-", "m").replace(".", "p"))
    if country_name and str(country_name).strip():
        c = country(str(country_name).strip())
        return dict(kind="country", name=c["name"], box=main_box(c["geom"]), iso=c["iso"], point=None, key=slug(c["name"]))
    r = slug(region or default)
    if r not in REGIONS:
        try:                                              # (a country typed into the region box)
            c = country(str(region).strip())
            return dict(kind="country", name=c["name"], box=main_box(c["geom"]), iso=c["iso"], point=None, key=slug(c["name"]))
        except ValueError:
            raise ValueError(f"region must be one of {', '.join(REGIONS)} or a country name (got {region!r})") from None
    return dict(kind="world" if r == "world" else "region", name=REGION_NAMES[r], box=REGIONS[r], iso=None, point=None, key=r)


def default_boundaries(place: dict) -> str:
    """Country + districts on a country map, country borders on a larger map (the default of every topic)."""
    return "admin2" if place["kind"] == "country" else "country"


# ---------------------------------------------------------------------------------------------------------- map grids
def fit_grid(box, w: int, h: int, proj: str | None = None, pad: float = 0.02) -> C.MapGrid:
    """A grid of exactly w x h pixels that holds the box (west, east, south, north). Lambert azimuthal equal-area
    centred on the box by default; Equal Earth when the box is wider than 200 degrees."""
    from pyproj import Transformer

    west, east, south, north = box
    lon0, lat0 = (west + east) / 2, (south + north) / 2
    if proj is None:
        proj = f"+proj=eqearth +lon_0={lon0:.3f}" if east - west > 200 else f"+proj=laea +lat_0={lat0:.3f} +lon_0={lon0:.3f}"
    f = Transformer.from_crs("EPSG:4326", proj, always_xy=True)
    e2 = east - 1e-6 if east - west >= 360 else east
    lo = np.concatenate([np.linspace(west, e2, 80), np.full(80, e2), np.linspace(e2, west, 80), np.full(80, west)])
    la = np.concatenate([np.full(80, south), np.linspace(south, north, 80), np.full(80, north), np.linspace(north, south, 80)])
    x, y = f.transform(lo, la)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    width = max(x.max() - x.min(), (y.max() - y.min()) * w / h) * (1 + 2 * pad)
    return C.MapGrid.fit(proj, (x.min() + x.max()) / 2, (y.min() + y.max()) / 2, width, w, h)


def line_layer(grid: C.MapGrid, sets, bg_alpha: float = 0.0) -> np.ndarray:
    """Polylines drawn once as an RGBA picture on the grid. ``sets`` = [(lon/lat lines, colour, width px, alpha)]."""
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection

    fig = plt.figure(figsize=(grid.w / 100, grid.h / 100), dpi=100)
    fig.patch.set_alpha(bg_alpha)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, grid.w)
    ax.set_ylim(grid.h, 0)
    ax.axis("off")
    ax.patch.set_alpha(0)
    for lines, colour, width, alpha in sets:
        segs = []
        for ln in grid.lines(list(lines)):
            if len(ln) >= 2:
                segs.append(ln)
        if segs:
            ax.add_collection(LineCollection(segs, colors=[colour], linewidths=width, alpha=alpha, capstyle="round", joinstyle="round"))
    fig.canvas.draw()
    a = np.asarray(fig.canvas.buffer_rgba()).astype(np.float32) / 255.0
    plt.close(fig)
    return a[: grid.h, : grid.w]


def boundary_layer(grid: C.MapGrid, place: dict, boundaries: str | None, k: float = 1.0, colour="#dfe6f5", log=print) -> tuple[np.ndarray | None, list[str]]:
    """The boundary lines of a map as one RGBA picture, and the credit strings that ``gismaps.boundaries`` returns.

    ``boundaries``: none, country, admin1, admin2, admin3, auto, or several joined by "+"; ``None`` = the default of the
    place (country + districts on a country map, country borders on a larger one)."""
    choice = boundaries if boundaries not in (None, "", "default") else default_boundaries(place)
    if str(choice).lower() == "none":
        return None, []
    west, east, south, north = place["box"]
    world = east - west > 200
    bbox = None if world else (south - 2, north + 2, west - 3, east + 3)
    tol = max(grid.mpp / 111_000 * 0.5, 0.002)
    try:
        got = B.get_many(choice, country=place["iso"], bbox=bbox, tolerance=tol, detail="110m" if world else "50m",
                         point=place.get("point"), cache=work() / "boundaries", log=log)
    except Exception as err:  # noqa: BLE001  (offline: a map without lines, and it says so)
        log(f"boundaries: not drawn ({type(err).__name__}: {err})")
        return None, []
    cw = (0.8, 0.55) if world else (1.5, 0.8)
    style = {"coast": (1.0, 0.55), "country": cw, "admin1": (1.0, 0.6), "admin2": (0.55, 0.32), "admin3": (0.4, 0.26), "city": (1.6, 0.9)}
    sets = [(got["lines"][lev], colour, style[lev][0] * k, style[lev][1]) for lev in ("admin3", "admin2", "admin1", "coast", "country", "city")
            if lev in got["lines"]]
    for n in got.get("notes", []):
        log(n)
    return (line_layer(grid, sets) if sets else None), list(got.get("credits", []))


def put(img: np.ndarray, layer: np.ndarray | None) -> np.ndarray:
    """Lay an RGBA line layer over an RGB picture."""
    if layer is None:
        return img
    return img * (1 - layer[..., 3:4]) + layer[..., :3] * layer[..., 3:4]


@lru_cache(maxsize=1)
def _places() -> list[tuple[str, float, float, float]]:
    import cartopy.io.shapereader as shp

    rows = []
    for r in shp.Reader(shp.natural_earth(resolution="50m", category="cultural", name="populated_places")).records():
        a = r.attributes
        rows.append((a.get("NAME") or a.get("name"), float(a["LATITUDE"]), float(a["LONGITUDE"]), float(a.get("POP_MAX") or 0)))
    return sorted(rows, key=lambda r: -r[3])


def places(grid: C.MapGrid, n: int = 6, min_px: float = 150.0, margin: float = 70.0, iso_geom=None) -> list[tuple[str, float, float]]:
    """The ``n`` largest Natural Earth places on the grid that keep ``min_px`` from each other: (name, x, y) in grid
    pixels. ``iso_geom`` (a shapely geometry) keeps only places inside it."""
    import shapely

    out = []
    for name, lat, lon, _pop in _places():
        x, y = (float(v) for v in grid.xy(lon, lat))
        if not (np.isfinite(x) and margin < x < grid.w - margin and margin * 0.5 < y < grid.h - margin * 0.5):
            continue
        if iso_geom is not None and not iso_geom.contains(shapely.Point(lon, lat)):
            continue
        if all(np.hypot(x - q[1], y - q[2]) > min_px for q in out):
            out.append((name, x, y))
            if len(out) >= n:
                break
    return out


# ---------------------------------------------------------------------------------------------------- colour and maths
def dark_diverging(neg=("#8fe3ff", "#2a86c8"), pos=("#d2562c", "#ffd98a"), mid="#141c33"):
    """A diverging colour map with a dark middle (zero = the ground of the map) that gets lighter in both directions:
    blue for less, orange for more. Lightness tells the size of the change, hue its sign."""
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list("dark_diverging", [neg[0], neg[1], mid, pos[0], pos[1]], N=256)


def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def nice_number(v: float, digits: int = 3) -> str:
    """12345678 -> "12.3 million"; 1234 -> "1,234"."""
    a = abs(v)
    if a >= 1e9:
        return f"{v / 1e9:.{max(digits - len(str(int(a / 1e9))), 0)}f} billion"
    if a >= 1e6:
        return f"{v / 1e6:.{max(digits - len(str(int(a / 1e6))), 0)}f} million"
    return f"{v:,.0f}"


def steps_timeline(n: int, fps: int, move_s: float, hold_s: float, end_s: float) -> list[float]:
    """Frame positions for ``n`` steps (epochs, years): rest on a step, glide to the next one, rest longer at the end."""
    pos: list[float] = []
    for i in range(n - 1):
        pos += [float(i)] * max(1, int(round(hold_s * fps)))
        m = max(1, int(round(move_s * fps)))
        pos += [i + float(smoothstep((j + 1) / (m + 1))) for j in range(m)]
    pos += [float(n - 1)] * max(1, int(round(end_s * fps)))
    return pos


def linear_timeline(n: int, fps: int, seconds: float, end_s: float) -> list[float]:
    """Frame positions that run evenly from the first step to the last in ``seconds``, then rest."""
    m = max(2, int(round(seconds * fps)))
    return [float(v) for v in np.linspace(0, n - 1, m)] + [float(n - 1)] * max(1, int(round(end_s * fps)))


# ------------------------------------------------------------------------------------------------------ frame furniture
def wrap(text: str, size: float, width: float) -> list[str]:
    """Break a text so that it fits ``width`` design pixels at type size ``size`` (an average letter is 0.47 x size)."""
    out = []
    for para in str(text).split("\n"):
        out += textwrap.wrap(para, max(8, int(width / (size * 0.47)))) or [""]
    return out


def header(ax, title: str, subtitle: str = "") -> None:
    """The title (what the picture shows) and one line under it, across the top of the frame."""
    size = 50 if len(title) <= 58 else max(34, int(50 * 58 / len(title)))
    C.text(ax, 40, 74, title, size, family=C.SERIF, weight="bold")
    if subtitle:
        C.text(ax, 42, 120, subtitle, 23 if len(subtitle) <= 150 else 20, family=C.SERIF, style="italic", colour=_nl_col("#d9d4c7"))


def clock(ax, big: str, small: str = "", y: float = 236) -> float:
    """The big date of the side panel (the first reading of the clock). Returns the y below it."""
    x = SIDE[0]
    size = 104 if len(big) <= 5 else (84 if len(big) <= 8 else (64 if len(big) <= 12 else 50))
    C.text(ax, x - 4, y, big, size, family=C.SERIF, weight="bold", colour=C.AMBER)
    if small:
        C.text(ax, x, y + 34, small, 21, colour=C.MUTED)
        return y + 50
    return y + 16


def counter(ax, value: str, label: str, y: float, colour=C.INK) -> float:
    """One number with its meaning under it. Returns the y below it."""
    x = SIDE[0]
    size = 46 if len(value) <= 20 else 38
    C.text(ax, x, y + size * 0.82, value, size, weight="bold", colour=colour)
    yy = y + size * 0.82
    for ln in wrap(label, 19, SIDE[2]):
        yy += 26
        C.text(ax, x, yy, ln, 19, colour=C.MUTED)
    return yy + 14


def bar_chart(ax, y: float, h: float, labels, values, pos: float, title: str, colour=C.AMBER, fmt="{:g}", tick_every: int = 1,
              vmax: float | None = None, grow: bool = True, highlight=None, marks=None, vmin: float = 0.0) -> None:
    """Bars with a playhead (the second reading of the clock). ``pos`` is the position among the bars (0 .. n-1).
    ``grow`` True: bars appear as the clock reaches them; False: all bars are there, the passed ones are bright."""
    from matplotlib.patches import Rectangle

    x, w = SIDE[0], SIDE[2]
    values = np.asarray(values, float)
    n = len(values)
    top = float(vmax if vmax is not None else np.nanmax(values) * 1.08 or 1.0)
    C.text(ax, x, y - 30, title, 18, colour=C.MUTED)
    C.text(ax, x, y - 9, "the tallest bar would reach " + fmt.format(top), 14, colour=_nl_col("#7f89a3"))
    base = y + h
    ax.plot([x, x + w], [base, base], color=C.MUTED, lw=0.8, zorder=6)
    ax.plot([x, x + w], [y, y], color=_nl_col("#2a3556"), lw=0.6, zorder=5)
    slot = w / n
    bw = slot * (0.74 if n <= 40 else 0.9)
    for i in range(n):
        v = values[i]
        if not np.isfinite(v):
            continue
        seen = float(np.clip(pos - i + 1, 0, 1))
        frac = seen if grow else 1.0
        bh = h * (v - vmin) / (top - vmin) * frac
        if bh <= 0:
            continue
        a = 1.0 if (grow or seen >= 1) else 0.28 + 0.72 * seen
        col = highlight[i] if highlight is not None and highlight[i] else colour
        ax.add_patch(Rectangle((x + i * slot + (slot - bw) / 2, base - bh), bw, bh, fc=col, ec="none", alpha=a, zorder=6))
    for i in range(n):
        if i % tick_every == 0 or i == n - 1 and (n - 1) % tick_every > tick_every * 0.6:
            C.text(ax, x + (i + 0.5) * slot, base + 22, str(labels[i]), 15, colour=C.MUTED, ha="center")
    px = x + (float(np.clip(pos, 0, n - 1)) + 0.5) * slot
    ax.plot([px, px], [y - 2, base + 4], color=C.INK, lw=1.4, zorder=7)
    for m in marks or []:
        mx = x + (m[0] + 0.5) * slot
        ax.plot([mx, mx], [y + 6, base], color=m[2] if len(m) > 2 else C.MUTED, lw=1.0, ls=(0, (3, 3)), zorder=5)
        C.text(ax, mx + 5, y + 20, m[1], 14, colour=m[2] if len(m) > 2 else C.MUTED)


def line_chart(ax, y: float, h: float, xs, ys, pos: float, title: str, colour=C.AMBER, ylim=None, zero: bool = True, xticks=None,
               yticks=None, unit: str = "", neg_colour=_nl_col("#6fc3ff"), marks=None, extra=None) -> None:
    """A line with a playhead; the part already passed is bright, the rest faint. ``zero`` draws the zero line.
    ``xticks`` = [(index, label)], ``marks`` = [(index, label)] vertical marks, ``extra`` = [(ys, colour)] faint lines."""
    x, w = SIDE[0], SIDE[2]
    ys = np.asarray(ys, float)
    n = len(ys)
    lo, hi = ylim if ylim else (float(np.nanmin(ys)), float(np.nanmax(ys)))
    if hi - lo < 1e-9:
        hi = lo + 1

    def Y(v):
        return y + h - (np.asarray(v, float) - lo) / (hi - lo) * h

    def X(i):
        return x + np.asarray(i, float) / max(n - 1, 1) * w

    C.text(ax, x, y - 12, title, 18, colour=C.MUTED)
    ax.plot([x, x + w, x + w, x, x], [y, y, y + h, y + h, y], color=_nl_col("#2a3556"), lw=0.8, zorder=5)
    for t in yticks or []:
        ax.plot([x, x + w], [Y(t), Y(t)], color=_nl_col("#2a3556"), lw=0.6, zorder=5)
        C.text(ax, x + w + 6, float(Y(t)) + 5, f"{t:g}{unit}", 14, colour=C.MUTED)
    if zero and lo < 0 < hi:
        ax.plot([x, x + w], [Y(0), Y(0)], color=C.INK, lw=1.3, zorder=6)
    for ey, ec in extra or []:
        ax.plot(X(np.arange(len(ey))), np.clip(Y(ey), y, y + h), color=ec, lw=1.0, alpha=0.7, zorder=6)
    idx = np.arange(n)
    ax.plot(X(idx), Y(ys), color=colour, lw=1.2, alpha=0.3, zorder=6)
    k = int(np.floor(pos))
    xi = np.append(idx[: k + 1], pos) if pos > k and k + 1 < n else idx[: k + 1]
    yi = np.interp(xi, idx, ys)
    if zero and lo < 0 < hi:                               # below zero the passed line changes colour
        ax.plot(X(xi), Y(np.where(yi >= 0, yi, np.nan)), color=colour, lw=2.6, zorder=7)
        ax.plot(X(xi), Y(np.where(yi < 0, yi, np.nan)), color=neg_colour, lw=2.6, zorder=7)
        ax.fill_between(X(xi), Y(np.minimum(yi, 0)), float(Y(0)), color=neg_colour, alpha=0.35, lw=0, zorder=6)
    else:
        ax.plot(X(xi), Y(yi), color=colour, lw=2.6, zorder=7)
    px = float(X(pos))
    ax.plot([px, px], [y, y + h], color=C.INK, lw=1.4, zorder=8)
    ax.plot([px], [float(Y(np.interp(pos, idx, ys)))], "o", ms=7, color=C.INK, zorder=9)
    for i, lab in xticks or []:
        ax.plot([X(i), X(i)], [y + h, y + h + 5], color=C.MUTED, lw=0.8, zorder=6)
        C.text(ax, float(X(i)), y + h + 24, lab, 15, colour=C.MUTED, ha="center")
    for m in marks or []:
        ax.plot([X(m[0]), X(m[0])], [y, y + h], color=neg_colour, lw=1.0, ls=(0, (3, 3)), zorder=6)
        C.text(ax, float(X(m[0])) + 5, y + 18, m[1], 14, colour=neg_colour)


def notes(ax, lines, y_bottom: float = 1046, size: float = 15.5) -> float:
    """What is not literal and where the data come from, stacked upwards from the bottom of the side panel.
    ``lines`` = [(kind, text)]: kind "note" (what is not literal) or "data" (source and licence). Returns the top y."""
    x = SIDE[0]
    rows = []
    for kind, text in lines:
        for i, ln in enumerate(wrap(text, size, SIDE[2] - 4)):
            rows.append((kind, ln, i == 0))
    yy = y_bottom - (len(rows) - 1) * size * 1.42
    top = yy - size
    for kind, ln, _first in rows:
        C.text(ax, x, yy, ln, size, colour=_nl_col("#c9c3b4") if kind == "note" else C.MUTED, style="italic" if kind == "note" else "normal")
        yy += size * 1.42
    return top


def map_frame(ax) -> None:
    x, y, w, h = MAP
    ax.plot([x, x + w, x + w, x, x], [y, y, y + h, y + h, y], color=_nl_col("#2a3556"), lw=1.0, zorder=4)


def label_places(ax, pts, size: float = 18, colour=C.INK, dot="#f1ede4") -> None:
    """City names on the map: ``pts`` = [(name, x, y)] in map pixels (design units)."""
    for name, x, y in pts:
        ax.plot([MAP[0] + x], [MAP[1] + y], "o", ms=4.2, color=dot, mec=C.BG, mew=1.0, zorder=8)
        C.halo(C.text(ax, MAP[0] + x + 9, MAP[1] + y + 6, name, size, colour=colour, zorder=9), 2.8)


def colourbar(ax, y: float, cmap, vmin, vmax, ticks, label, fmt="{:g}", norm=None, w: float | None = None) -> float:
    """A colour bar in the side panel. Returns the y below it."""
    C.colourbar(ax, SIDE[0], y, w or SIDE[2], 16, cmap, vmin, vmax, ticks, label, size=15.5, fmt=fmt, norm=norm)
    return y + 60


# ---------------------------------------------------------------------------------------------------------------- scene
def author_name(author) -> str:
    """The name for the credit line: "" for None, "", "none" or "no"."""
    t = "" if author is None else str(author).strip()
    return "" if t.lower() in ("", "none", "no", "false") else t


def finish(fig, ax, path, author=AUTHOR):
    """Add the credit line "Map created by <name>" (small, bottom left, under the map, clear of everything else) and
    save the frame."""
    name = author_name(author)
    if name:
        C.text(ax, MAP[0] + 4, H - 13, f"Map created by {name}", 17, colour=_nl_col("#c9c3b4"))
    return C.finish(fig, path)


class Scene:
    """One topic with its data loaded. A subclass sets ``steps`` (how many time steps), ``stem`` (file name),
    ``facts`` (the numbers the frame prints, for the JSON record) and ``credits`` and gives ``draw``."""

    topic = ""
    steps = 1
    stem = "theme"
    poster_pos: float = 0.0
    facts: dict = {}
    credits: list = []
    author: str = AUTHOR

    def timeline(self, fast: bool, fps: int) -> list[float]:
        return steps_timeline(self.steps, fps, 0.5 if fast else 0.9, 0.25 if fast else 0.5, 1.2 if fast else 2.5)

    def draw(self, pos: float, path, scale: float = 1.0):  # pragma: no cover  (each topic gives its own)
        raise NotImplementedError


def n_workers() -> int:
    if os.environ.get("GIS_WORKERS"):
        return max(1, int(os.environ["GIS_WORKERS"]))
    return max(1, min(4, (os.cpu_count() or 2)))


def render_frames(topic: str, params: dict, scene: Scene, positions: list[float], folder: Path, scale: float, log=print) -> None:
    """Draw every frame of ``positions`` into ``folder`` as f_00000.png ... A frame that repeats the one before it is
    copied, not drawn. With more than one worker the frames are shared out among processes that load the same
    (cached) data: ``python -m gismaps.themes _frames job.json i n``."""
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    uniq, first = [], {}
    for k, p in enumerate(positions):
        key = round(float(p), 4)
        if key not in first:
            first[key] = k
            uniq.append(k)
    workers = min(n_workers(), max(1, len(uniq) // 8))
    t0 = time.time()
    if workers <= 1:
        for k in uniq:
            scene.draw(positions[k], folder / f"f_{k:05d}.png", scale)
    else:
        job = folder / "job.json"
        job.write_text(json.dumps(dict(topic=topic, params=params, positions=positions, frames=uniq, scale=scale, folder=str(folder))), encoding="utf-8")
        env = dict(os.environ, GIS_WORKERS="1", MPLBACKEND="Agg")
        root = str(Path(__file__).resolve().parents[2])
        env["PYTHONPATH"] = root + os.pathsep + env.get("PYTHONPATH", "")
        procs = []
        for i in range(workers):
            lf = open(folder / f"_w{i}.log", "w")
            procs.append((subprocess.Popen([sys.executable, "-m", "gismaps.themes", "_frames", str(job), str(i), str(workers)],
                                           stdout=lf, stderr=subprocess.STDOUT, env=env), lf))
        for p, lf in procs:
            code = p.wait()
            lf.close()
            if code:
                raise RuntimeError(f"a frame worker failed (exit {code}): " + Path(lf.name).read_text(errors="replace")[-600:])
    for k, p in enumerate(positions):                       # the repeated frames
        src = first[round(float(p), 4)]
        if src != k:
            shutil.copyfile(folder / f"f_{src:05d}.png", folder / f"f_{k:05d}.png")
    log(f"drew {len(uniq)} frames ({len(positions)} with the rests) in {time.time() - t0:.0f} s with {workers} process(es)")


def worker(job_file: str, i: int, n: int) -> None:
    """One frame worker (see ``render_frames``)."""
    from . import build, native_look

    job = json.loads(Path(job_file).read_text(encoding="utf-8"))
    with native_look.from_env():                              # the look of the parent process, if any
        scene = build(job["topic"], log=lambda *a, **k: None, **job["params"])
        for j, k in enumerate(job["frames"]):
            if j % n == i:
                scene.draw(job["positions"][k], Path(job["folder"]) / f"f_{k:05d}.png", job["scale"])


def encode(folder: Path, out: Path, fps: int, crf: int = 18) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([C.ffmpeg_exe(), "-v", "error", "-y", "-framerate", str(fps), "-i", str(folder / "f_%05d.png"),
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf),
                    "-movflags", "+faststart", str(out)], check=True)
    return out


def to_gif(mp4: Path, gif: Path, width: int = 720, fps: int = 10) -> Path:
    """A GIF from the video (one palette for the whole clip, so the colours do not flicker)."""
    vf = f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
    subprocess.run([C.ffmpeg_exe(), "-v", "error", "-y", "-i", str(mp4), "-filter_complex", vf, str(gif)], check=True)
    return gif


def _changed(topic: str, params: dict) -> dict:
    """The parameters that differ from the topic's defaults (the author always, it is handled apart)."""
    from . import parameters

    spec = parameters(topic)
    return {k: v for k, v in params.items() if k == "author" or k not in spec or v != spec[k]["default"]}


LOOK_WORDS = ("theme", "chart", "icon", "background", "palette")


def cli_command(topic: str, params: dict, outputs, full: bool, preset: str | None = None, look: dict | None = None) -> str:
    """The one-line command that makes the same pictures."""
    parts = ["python -m gismaps.themes", topic, "make"]
    if preset:
        parts += ["--preset", preset]
    else:
        for k, v in _changed(topic, params).items():
            if k == "author":
                if author_name(v) != AUTHOR:
                    parts.append(f'--author="{author_name(v)}"' if author_name(v) else "--no-author")
                continue
            if v is None or v == "":
                continue
            s = ",".join(str(q) for q in v) if isinstance(v, (list, tuple)) else str(v)
            flag = "--" + k.replace("_", "-")
            parts.append(f'{flag}="{s}"' if (" " in s or s.startswith("-") or "," in s) else f"{flag} {s}")
    parts += [f"--{k} {v}" for k, v in (look or {}).items() if k in LOOK_WORDS and v not in (None, "", "default", "auto")]
    parts += ["--outputs", ",".join(outputs)]
    if full:
        parts.append("--full")
    return " ".join(parts)


def python_call(topic: str, params: dict, outputs, full: bool, preset: str | None = None, look: dict | None = None) -> str:
    args = [f"preset={preset!r}"] if preset else [f"{k}={v!r}" for k, v in _changed(topic, params).items() if v not in (None, "") and k != "author"]
    if author_name(params.get("author", AUTHOR)) != AUTHOR:
        args.append(f"author={author_name(params.get('author')) or None!r}")
    args += [f"{k}={v!r}" for k, v in (look or {}).items() if k in LOOK_WORDS and v not in (None, "", "default", "auto")]
    args += [f"outputs={tuple(outputs)!r}", f"fast={not full}"]
    return "from gismaps import themes\n\nmade = themes.make(" + repr(topic) + ", " + ", ".join(args) + ')\nprint(made["poster"], made["video"], made["gif"])'


def run(topic: str, scene: Scene, params: dict, outputs=("poster",), out_dir="out", fast: bool = True, preset: str | None = None,
        stem: str | None = None, log=print, look: dict | None = None) -> dict:
    """Make the outputs of a scene and write ``<stem>.json`` (the recorded parameters) next to them.

    FAST: poster 1280 x 720, clip 1280 x 720 at 12 frames a second. FULL: poster 3840 x 2160, clip 1920 x 1080 at 30."""
    outputs = tuple(o for o in OUTPUTS if o in set(outputs))
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = stem or scene.stem
    made = dict(poster=None, video=None, gif=None, json=None, stem=stem, scene=scene, facts=scene.facts, topic=topic, params=params)
    if "poster" in outputs:
        t0 = time.time()
        made["poster"] = Path(scene.draw(scene.poster_pos, out_dir / f"{stem}.png", 2 / 3 if fast else 2.0))
        log(f"poster: {made['poster']} ({time.time() - t0:.0f} s)")
    if "video" in outputs or "gif" in outputs:
        fps = 12 if fast else 30
        positions = scene.timeline(fast, fps)
        if os.environ.get("GISMAPS_TEST_CLIP_SECONDS"):      # (the combination checks: a short test clip, the last seconds)
            positions = positions[-max(2, int(float(os.environ["GISMAPS_TEST_CLIP_SECONDS"]) * fps)):]
        frames = out_dir / f"frames_{stem}"
        render_frames(topic, params, scene, positions, frames, 2 / 3 if fast else 1.0, log)
        mp4 = encode(frames, out_dir / f"{stem}.mp4", fps)
        shutil.rmtree(frames, ignore_errors=True)
        log(f"video: {mp4} ({len(positions) / fps:.1f} s, {mp4.stat().st_size / 1e6:.1f} MB)")
        if "gif" in outputs:
            made["gif"] = to_gif(mp4, out_dir / f"{stem}.gif", 640 if fast else 720, 8 if fast else 10)
            log(f"GIF: {made['gif']} ({made['gif'].stat().st_size / 1e6:.1f} MB)")
        if "video" in outputs:
            made["video"] = mp4
        else:
            mp4.unlink()
    from .. import __version__

    record = dict(topic=topic, preset=preset, parameters=params, outputs=list(outputs), full_size=not fast,
                  install=PIP, command=cli_command(topic, params, outputs, not fast, preset, look),
                  python=python_call(topic, params, outputs, not fast, preset, look), gismaps_version=__version__,
                  title=getattr(scene, "title", ""), author=author_name(scene.author) or None,
                  credit_line=f"Map created by {author_name(scene.author)}" if author_name(scene.author) else None, facts=scene.facts, credits=scene.credits,
                  files={k: made[k].name for k in ("poster", "video", "gif") if made[k]})
    if look:                                                  # a dark theme on the topic's own layout (native_look)
        record["look"] = dict(look, drawn_by="the topic's own layout in the colours of the theme (gismaps.themes.native_look)")
    made["json"] = out_dir / f"{stem}.json"
    made["json"].write_text(json.dumps(record, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return made
