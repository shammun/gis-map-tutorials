"""Sea ice: the ice cover of the Arctic (or the Antarctic) in one month of the year, year after year since 1979.

Data: NOAA/NSIDC Sea Ice Index, version 4 (Fetterer, Knowles, Meier, Savoie, Windnagel and Stafford; National Snow
and Ice Data Center, doi:10.7265/a98x-0f50). Monthly mean ice concentration from passive-microwave satellites on a
25 km polar grid, and the monthly extent (the area of ocean with at least 15 % ice). Open HTTPS, no account; NSIDC
asks for the citation. One small picture (0.7 MB) per year.

The amber line is the ice edge of the first year of the animation, kept on every frame: one epoch's footprint under
all the later ones.
"""
from __future__ import annotations

import csv
import struct

import numpy as np

from .native_look import col as _nl_col

from . import core as K
from ..styles import common as C

TITLE = "Sea ice"
BASE = "https://noaadata.apps.nsidc.org/NOAA/G02135"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
CREDIT = "Sea ice: NOAA/NSIDC Sea Ice Index, Version 4 (Fetterer et al.), National Snow and Ice Data Center"
#: the two polar grids of the index: PROJ string, upper-left corner (m), cell (m), columns, rows
GRIDS = {
    "north": dict(proj="+proj=stere +lat_0=90 +lat_ts=70 +lon_0=-45 +a=6378273 +b=6356889.449 +units=m", x0=-3850000.0, y0=5850000.0, cell=25000.0,
                  nx=304, ny=448, letter="N", name="Arctic"),
    "south": dict(proj="+proj=stere +lat_0=-90 +lat_ts=-70 +lon_0=0 +a=6378273 +b=6356889.449 +units=m", x0=-3950000.0, y0=4350000.0, cell=25000.0,
                  nx=316, ny=332, letter="S", name="Antarctic"),
}
PARAMS = {
    "hemisphere": dict(default="north", help="north (Arctic) or south (Antarctic)", choices=["north", "south"]),
    "month": dict(default=9, help="the month, 1 to 12 (September = the Arctic minimum, March = its maximum)"),
    "years": dict(default="1979-latest", help='first and last year; "1979-latest" ends at the newest year on record (found when the map is made)'),
    "boundaries": dict(default="none", help="none (the coast alone) or country borders", choices=["none", "country"]),
}
PRESETS = {
    "arctic_september": dict(title="The Arctic's summer ice, every September since 1979",
                             blurb="The yearly minimum of the Arctic ice cover, with the ice edge of 1979 kept as a line.",
                             params=dict(hemisphere="north", month=9, years="1979-2026")),
    "arctic_march": dict(title="The Arctic's winter ice, every March since 1979",
                         blurb="The yearly maximum changes far less than the minimum: the ice still grows back each winter.",
                         params=dict(hemisphere="north", month=3, years="1979-2026")),
    "antarctic_february": dict(title="Antarctic sea ice at its summer minimum, every February since 1979",
                               blurb="Little trend for decades, then the four lowest Februaries of the record, 2022 to 2025.",
                               params=dict(hemisphere="south", month=2, years="1979-2026")),
}


def listing() -> str:
    return "Months: 1 to 12. Years: 1979 to the newest year the index holds (a few months have no data: December 1987 and January 1988)."


# ------------------------------------------------------------------------------------------------------------- the data
def read_tiff_u16(path) -> np.ndarray:
    """A single-band, uncompressed 16-bit TIFF as an array (the Sea Ice Index pictures; no extra package needed)."""
    b = open(path, "rb").read()
    end = "<" if b[:2] == b"II" else ">"
    (off,) = struct.unpack(end + "I", b[4:8])
    (n,) = struct.unpack(end + "H", b[off:off + 2])
    tags = {}
    for i in range(n):
        tag, typ, cnt, val = struct.unpack(end + "HHI4s", b[off + 2 + 12 * i: off + 14 + 12 * i])
        size = {1: 1, 2: 1, 3: 2, 4: 4, 12: 8}.get(typ, 4)
        fmt = {1: "B", 2: "c", 3: "H", 4: "I", 12: "d"}.get(typ, "I")
        if size * cnt <= 4:
            vals = struct.unpack(end + fmt * cnt, val[: size * cnt])
        else:
            (o,) = struct.unpack(end + "I", val)
            vals = struct.unpack(end + fmt * cnt, b[o:o + size * cnt])
        tags[tag] = vals
    if tags.get(259, (1,))[0] != 1 or tags.get(258, (16,))[0] != 16:
        raise ValueError("not an uncompressed 16-bit TIFF")
    w, h = tags[256][0], tags[257][0]
    data = b"".join(b[o:o + c] for o, c in zip(tags[273], tags[279]))
    return np.frombuffer(data, dtype=end + "u2", count=w * h).reshape(h, w)


def concentration(hemisphere: str, year: int, month: int, log=print) -> np.ndarray | None:
    """Monthly mean ice concentration in tenths of a per cent (0..1000; 2510 = pole hole, 2530 = coast, 2540 = land,
    2550 = missing); ``None`` when the index has no picture for that month."""
    g = GRIDS[hemisphere]
    name = f"{g['letter']}_{year}{month:02d}_concentration_v4.0.tif"
    url = f"{BASE}/{hemisphere}/monthly/geotiff/{month:02d}_{ABBR[month - 1]}/{name}"
    try:
        p = K.fetch(url, f"seaice/{name}", 1, f"sea ice {ABBR[month - 1]} {year}", log=lambda *a: None)
    except OSError:
        return None
    a = read_tiff_u16(p)
    return a if a.shape == (g["ny"], g["nx"]) else None


def extent(hemisphere: str, month: int, log=print) -> dict[int, float]:
    """year -> monthly ice extent in million km2 (the index's own number)."""
    g = GRIDS[hemisphere]
    name = f"{g['letter']}_{month:02d}_extent_v4.0.csv"
    # (the table grows by a row a year: the copy is kept per month of reading, so "latest" never uses an older table)
    p = K.fetch(f"{BASE}/{hemisphere}/monthly/data/{name}", f"seaice/{K.month_key()}/{name}", 1, "the monthly ice extent table",
                log=lambda *a: None)
    out = {}
    for row in csv.reader(open(p, encoding="utf-8")):
        try:
            y, v = int(row[0]), float(row[4])
        except (ValueError, IndexError):
            continue
        if v > 0:
            out[y] = v
    return out


# ------------------------------------------------------------------------------------------------------------ the scene
class SeaIce(K.Scene):
    topic = "seaice"

    def __init__(self, hemisphere="north", month=9, years="1979-latest", boundaries="none", log=print):
        self.log, self.boundaries, self.hemi = log, boundaries, hemisphere
        self.g = GRIDS[hemisphere]
        self.month = int(month)
        if not 1 <= self.month <= 12:
            raise ValueError("month is 1 to 12")
        ext = extent(hemisphere, self.month, log)
        y0, y1 = K.parse_years(years, 1978, max(ext))
        g = self.g                                            # (only the pictures not in the cache need room)
        missing = sum(not (K.work() / "seaice" / f"{g['letter']}_{y}{self.month:02d}_concentration_v4.0.tif").is_file() for y in range(y0, y1 + 1))
        if missing:
            K.disk_check(missing * 0.7e6, "sea ice pictures")
        self.years, self.ext, stack = [], [], []
        for y in range(y0, y1 + 1):
            if y not in ext:
                continue
            a = concentration(hemisphere, y, self.month, log)
            if a is None:
                continue
            self.years.append(y)
            self.ext.append(ext[y])
            stack.append(a)
        if len(self.years) < 2:
            raise ValueError(f"fewer than two years of {MONTHS[self.month - 1]} ice in years = {years!r}")
        log(f"sea ice: {len(self.years)} years of {MONTHS[self.month - 1]}, {self.years[0]} to {self.years[-1]}")
        raw = np.stack(stack)
        self.land = (raw[0] == 2540) | (raw[0] == 2530)
        conc = np.where(raw == 2510, 1000, raw).astype(np.float32)        # the pole hole (no satellite view) lies inside the ice
        self.conc = np.where(conc <= 1000, conc / 10.0, 0.0)              # per cent
        self.ext = np.array(self.ext)
        self.steps = len(self.years)
        self.poster_pos = float(int(np.argmin(self.ext)))                 # the poster: the year with the least ice
        k_lo, k_hi = int(np.argmin(self.ext)), int(np.argmax(self.ext))
        slope = float(np.polyfit(self.years, self.ext, 1)[0])
        mname, where = MONTHS[self.month - 1], self.g["name"]
        self.title = f"{where} sea ice in {mname}, {self.years[0]} to {self.years[-1]}"
        self.subtitle = (f"Monthly mean ice concentration from satellites (25 km cells). The amber line is the ice edge of {mname} {self.years[0]}; "
                         "the poster shows the year with the least ice.")
        self.stem = f"seaice_{hemisphere}_{self.month:02d}"
        self.facts = dict(hemisphere=hemisphere, month=mname, years=[self.years[0], self.years[-1]],
                          extent_million_km2={str(y): float(v) for y, v in zip(self.years, self.ext)},
                          least=dict(year=self.years[k_lo], extent=float(self.ext[k_lo])), most=dict(year=self.years[k_hi], extent=float(self.ext[k_hi])),
                          trend_million_km2_per_decade=round(slope * 10, 3),
                          trend_percent_per_decade_of_first_ten_years=round(slope * 10 / float(self.ext[:10].mean()) * 100, 1),
                          data_version=f"Sea Ice Index v4.0, {mname} table read {K.time.strftime('%Y-%m-%d')}; newest year on record {max(ext)}",
                          newest_year_on_record=int(max(ext)))
        self.slope = slope
        self.credits = [CREDIT, "Coast: Natural Earth (public domain)"]
        self._static = {}

    def timeline(self, fast, fps):
        return K.steps_timeline(self.steps, fps, 0.14 if fast else 0.3, 0.1 if fast else 0.22, 1.5 if fast else 3.5)

    def static(self, scale: float) -> dict:
        key = round(scale, 3)
        if key in self._static:
            return self._static[key]
        g = self.g
        w, h = int(round(K.MAP[2] * scale)), int(round(K.MAP[3] * scale))
        cx, cy = g["x0"] + g["nx"] * g["cell"] / 2, g["y0"] - g["ny"] * g["cell"] / 2
        if self.hemi == "north":                                      # the Arctic Ocean, not the whole grid
            cx, cy, width = 0.0, 0.0, 7200e3 * w / h
        else:
            width = 8000e3 * w / h
        grid = C.MapGrid.fit(g["proj"], cx, cy, width, w, h)
        X = grid.x0 + (np.arange(w) + 0.5) * grid.mpp
        Y = grid.y1 - (np.arange(h) + 0.5) * grid.mpp
        XX, YY = np.meshgrid(X, Y)
        ix, iy = (XX - g["x0"]) / g["cell"] - 0.5, (g["y0"] - YY) / g["cell"] - 0.5
        inside = (ix > -0.5) & (ix < g["nx"] - 0.5) & (iy > -0.5) & (iy < g["ny"] - 0.5)
        land = grid.land(scale="50m")
        from .. import boundaries as B

        lat0, lat1 = (35, 90) if self.hemi == "north" else (-90, -45)
        sets = [(B.get("coast", bbox=(lat0, lat1, -180, 180), detail="50m")["lines"], _nl_col("#aab4cc"), 0.9 * scale, 0.7)]
        if self.boundaries == "country":
            sets.append((B.get("country", bbox=(lat0, lat1, -180, 180), detail="50m")["lines"], _nl_col("#aab4cc"), 0.6 * scale, 0.4))
        th = np.linspace(-180, 180, 361)
        sgn = 1 if self.hemi == "north" else -1
        grat = [np.c_[th, np.full_like(th, sgn * la)] for la in (60.0, 70.0, 80.0)] + [np.c_[np.full(40, lo), sgn * np.linspace(50, 89, 40)] for lo in range(-180, 180, 45)]
        sets.append((grat, _nl_col("#9aa3b8"), 0.5 * scale, 0.25))
        first = self.sample_raw(dict(ix=ix, iy=iy), self.conc[0])
        names = ([("Greenland", 73, -41), ("Russia", 66, 100), ("Canada", 63, -105), ("Alaska", 65, -152), ("North Pole", 89.9, 0), ("Europe", 62, 25)]
                 if self.hemi == "north" else [("Antarctica", -82, 60), ("Weddell Sea", -70, -42), ("Ross Sea", -74, -170), ("South America", -48, -70)])
        st = dict(grid=grid, ix=ix, iy=iy, inside=inside, land=land, lines=K.line_layer(grid, sets), first=first,
                  edge=self.first_edge(first, land, inside, scale),
                  labels=[(n, *(float(v) / scale for v in grid.xy(lo, la))) for n, la, lo in names])
        self._static[key] = st
        return st

    @staticmethod
    def first_edge(first: np.ndarray, land: np.ndarray, inside: np.ndarray, scale: float) -> np.ndarray:
        """The ice cover of the first year as a smooth 0..1 mask whose 0.5 contour is ONE closed ice edge.

        Step by step: the cells with at least 15 % ice (land counts as no ice, so where the ice touched a coast the
        line follows that coast instead of stopping); holes filled (islands inside the pack, the pole hole); specks
        smaller than 2 % of the largest ice area dropped; then smoothed a little so the line is not stair-stepped."""
        ndi = C.ndi
        ice = (ndi.gaussian_filter(first, 1.2 * scale) >= 15.0) & (land < 0.5) & inside
        ice = ndi.binary_fill_holes(ice)
        lab, n = ndi.label(ice)
        if n > 1:
            size = ndi.sum(ice, lab, np.arange(1, n + 1))
            keep = np.nonzero(size >= max(0.02 * size.max(), 40.0 * scale * scale))[0] + 1
            ice = np.isin(lab, keep)
        return ndi.gaussian_filter(ice.astype(np.float32), 1.5 * scale)

    @staticmethod
    def sample_raw(st: dict, a: np.ndarray) -> np.ndarray:
        return C.ndi.map_coordinates(a, [st["iy"], st["ix"]], order=1, mode="constant", cval=0.0)

    def draw(self, pos: float, path, scale: float = 1.0):
        import cmocean

        st = self.static(scale)
        i = int(np.clip(np.floor(pos), 0, self.steps - 1))
        t = float(pos - i)
        a = self.conc[i] if (t < 1e-6 or i + 1 >= self.steps) else self.conc[i] * (1 - t) + self.conc[i + 1] * t
        c = C.ndi.gaussian_filter(self.sample_raw(st, a), 0.8 * scale)
        sea = (1 - st["land"])
        ocean = np.broadcast_to(C.rgb(_nl_col("#0c1a33")), (*c.shape, 3)).copy()
        ice = cmocean.cm.ice(np.clip(0.25 + 0.75 * (c - 15) / 85.0, 0, 1))[..., :3].astype(np.float32)
        shade = C.hillshade(C.ndi.gaussian_filter(c, 2.0 * scale) / 100.0, 315, 45, zfactor=14.0 / scale)
        ice = np.clip(ice * (0.86 + 0.2 * shade[..., None]), 0, 1)
        img = C.over(ocean, ice, np.clip((c - 12) / 6.0, 0, 1) * sea * st["inside"])
        img = C.over(img, C.rgb(_nl_col("#27314d")), st["land"])
        img = K.put(img, st["lines"])
        fig, ax = C.canvas(K.W, K.H, scale=scale)
        K.header(ax, self.title, self.subtitle)
        C.show(ax, img, K.MAP[0], K.MAP[1], K.MAP[2], K.MAP[3])
        K.map_frame(ax)
        k = max(1, int(round(2 * scale)))
        xs = K.MAP[0] + (np.arange(c.shape[1])[::k] + 0.5) / scale
        ys = K.MAP[1] + (np.arange(c.shape[0])[::k] + 0.5) / scale
        ax.contour(xs, ys, st["edge"][::k, ::k], levels=[0.5], colors=[C.AMBER], linewidths=1.8, zorder=5)   # one closed edge
        for name, x, y in st["labels"]:
            if 30 < x < K.MAP[2] - 30 and 20 < y < K.MAP[3] - 20:
                C.halo(C.text(ax, K.MAP[0] + x, K.MAP[1] + y, name, 16, colour=_nl_col("#c9d2e6"), ha="center", zorder=6), 2.6)
        year = float(np.interp(pos, np.arange(self.steps), self.years))
        ext = float(np.interp(pos, np.arange(self.steps), self.ext))
        y = K.clock(ax, f"{year:.0f}", f"{MONTHS[self.month - 1]} mean")
        y = K.counter(ax, f"{ext:.2f} million km²", "ice extent: the ocean with at least 15 % ice (the index's own number)", y + 6)
        rel = (ext / self.ext[0] - 1) * 100
        y = K.counter(ax, f"{rel:+.0f} %".replace("-", "−"), f"compared with {MONTHS[self.month - 1]} {self.years[0]} (the amber line)", y)
        low = int(np.argmin(self.ext))
        hl = [(_nl_col("#6fc3ff") if j == low else None) for j in range(self.steps)]
        lab = [str(v) if v % 10 == 0 else "" for v in self.years]
        K.bar_chart(ax, y + 64, 160, lab, self.ext, pos, f"Ice extent each {MONTHS[self.month - 1]} (million km²); blue = the least, {self.years[low]}",
                    fmt="{:.1f}", highlight=hl, vmax=float(np.ceil(self.ext.max())))
        yb = y + 64 + 160 + 70
        K.colourbar(ax, yb, cmocean.cm.ice, 0, 1, [], "Ice concentration: the share of each 25 km cell that is ice")
        from .population import _relabel

        _relabel(ax, yb, ["15 %", "50 %", "100 %"], [0.25, 0.25 + 0.75 * 35 / 85, 1.0])
        K.notes(ax, [("note", "Not literal: a monthly mean, not one day; the shading only lifts the ice from the sea. Between two years the map is "
                      "blended. From 2025 the index uses a newer sensor (AMSR2)." + (" The small circle the satellites cannot see at the pole is drawn as ice." if self.hemi == "north" else "")),
                     ("data", "; ".join(self.credits) + f". Data through {MONTHS[self.month - 1]} {self.years[-1]} (read {K.time.strftime('%Y-%m-%d')}).")], size=15)
        return K.finish(fig, ax, path, self.author)


def build(log=print, **params) -> SeaIce:
    return SeaIce(log=log, **params)
