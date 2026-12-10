"""Night lights of a country, year by year (the ``night_lights`` indicator of the economy topic).

Data: "A harmonized global nighttime light dataset 1992-2018" and its yearly updates to 2024 (Li, Zhou, Zhao and Zhao,
Scientific Data 2020; figshare, doi:10.6084/m9.figshare.9828827; CC BY 4.0; no key). One global picture a year at 30 arc
seconds (about 1 km): the DMSP-OLS lights of 1992-2013 calibrated between satellites, and the VIIRS lights of 2014-2024
converted to the same 0-63 scale. Each yearly file is 20 to 40 MB; only the window of the map is kept.
"""
from __future__ import annotations

import re

import numpy as np

from . import core as K
from ..styles import common as C

ARTICLE = "https://api.figshare.com/v2/articles/9828827"
CREDIT = "Night lights: harmonised DMSP + VIIRS series, Li, Zhou, Zhao and Zhao 2020, figshare (CC BY 4.0)"
YEARS = (1992, 2024)
LIT = 7                                                # the authors' advice: values of 7 and below are noise


def files(log=print) -> dict[int, str]:
    """year -> download address of the yearly picture (from the figshare record)."""
    doc = K.fetch_json(ARTICLE, f"lights/{K.month_key()}/figshare_9828827.json", 1, "the file list of the night-light series", log)
    out = {}
    for f in doc["files"]:
        m = re.match(r"Harmonized_DN_NTL_(\d{4})_(calDMSP|simVIIRS)\.tif$", f["name"])
        if m:
            out[int(m.group(1))] = f["download_url"]
    return out


def window(box, year: int, max_cells: int = 1300, log=print) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The lights of one year inside the box (west, east, south, north): (values 0..63 (ny, nx), lats, lons)."""
    try:
        import rasterio
        from rasterio.enums import Resampling
        from rasterio.windows import from_bounds
    except ImportError as err:
        raise ImportError("the night lights need rasterio: pip install rasterio") from err
    urls = files(log)
    if year not in urls:
        raise ValueError(f"the night-light series has {min(urls)} to {max(urls)} (got {year})")
    p = K.fetch(urls[year], f"lights/ntl_{year}.tif", 45, f"night lights of {year}", log)
    west, east, south, north = box
    with rasterio.open(p) as ds:
        b = ds.bounds
        west, east, south, north = max(west, b.left), min(east, b.right), max(south, b.bottom), min(north, b.top)
        win = from_bounds(west, south, east, north, ds.transform).round_offsets().round_lengths()
        f = max(1, int(np.ceil(max(win.width, win.height) / max_cells)))
        ny, nx = int(win.height // f), int(win.width // f)
        a = ds.read(1, window=win, out_shape=(ny, nx), resampling=Resampling.average).astype(np.float32)
        t = ds.window_transform(win)
    lons = t.c + (np.arange(nx) + 0.5) * t.a * win.width / nx
    lats = t.f + (np.arange(ny) + 0.5) * t.e * win.height / ny
    return np.clip(a, 0, 63), lats, lons


class Lights(K.Scene):
    topic = "economy"

    def __init__(self, region="Bangladesh", point="", span=8.0, years="1992-2024", every=4, view="glow", boundaries="default", log=print, **_unused):
        self.log, self.boundaries, self.view = log, boundaries, view
        self.place = K.resolve_place(None if str(region).lower() in K.REGIONS else region, point, span, region)
        if self.place["kind"] not in ("country", "point"):
            raise ValueError("night_lights: give a country in region (for example region=\"Bangladesh\") or a point")
        have = files(log)                                    # the years of the series now (it grows by a year at a time)
        self.newest = max(have)
        y0, y1 = K.parse_years(years, min(have), self.newest)
        every = max(1, int(every))
        self.years = sorted({*range(y0, y1 + 1, every), y1})
        if len(self.years) < 2:
            raise ValueError(f"years = {years!r} leaves fewer than two years; the series has {min(have)} to {self.newest}")
        cache = K.work() / "lights" / f"{self.place['key']}_{'_'.join(str(y) for y in self.years)}.npz"
        if cache.exists():
            z = np.load(cache)
            self.stack, self.lat, self.lon = z["stack"].astype(np.float32), z["lat"], z["lon"]
        else:
            got = [window(self.place["box"], y, log=log) for y in self.years]
            self.stack, self.lat, self.lon = np.stack([g[0] for g in got]), got[0][1], got[0][2]
            np.savez_compressed(cache, stack=np.round(self.stack * 4).astype(np.uint8) / 4.0, lat=self.lat, lon=self.lon)
        if self.place["kind"] == "country":
            import shapely

            from .population import _geometry

            geom = _geometry(self.place["iso"])
            shapely.prepare(geom)
            LON, LAT = np.meshgrid(self.lon, self.lat)
            self.inside = shapely.contains_xy(geom, LON, LAT)
        else:
            self.inside = np.ones(self.stack.shape[1:], bool)
        area = np.cos(np.radians(self.lat))[:, None] * np.ones_like(self.stack[0])
        self.sol = np.array([float((s * area)[self.inside & (s > LIT)].sum()) for s in self.stack])        # sum of lights
        self.lit = np.array([float(area[self.inside & (s > LIT)].sum()) for s in self.stack]) / float(area[self.inside].sum())
        self.index = self.sol / max(self.sol[0], 1e-9) * 100.0
        self.steps = len(self.years)
        self.poster_pos = float(self.steps - 1)
        name = self.place["name"]
        if view == "change":
            self.title = f"{name} at night: brighter or darker than in {self.years[0]}"
            self.subtitle = (f"Light seen from space, {self.years[0]} to {self.years[-1]}, difference from {self.years[0]} on the 0 to 63 scale. "
                             "Zero is dark; orange = brighter, blue = darker.")
        else:
            self.title = f"{name} at night, {self.years[0]} to {self.years[-1]}"
            self.subtitle = "Light seen from space on a 0 to 63 scale, one picture a year: DMSP satellites to 2013, VIIRS from 2014."
        self.stem = f"economy_lights_{self.place['key']}_{view}"
        self.facts = dict(place=name, years=self.years, sum_of_lights_index={str(y): round(float(v), 1) for y, v in zip(self.years, self.index)},
                          lit_share={str(y): round(float(v), 4) for y, v in zip(self.years, self.lit)},
                          newest_year_of_series=int(self.newest),
                          data_version=f"Harmonized DMSP-VIIRS night lights (figshare 9828827), file list read {K.time.strftime('%Y-%m-%d')}; newest year {self.newest}")
        self.credits = [CREDIT, "Coast, borders and places: Natural Earth (public domain)"]
        self._static = {}

    def timeline(self, fast, fps):
        return K.steps_timeline(self.steps, fps, 0.5 if fast else 1.1, 0.25 if fast else 0.6, 1.2 if fast else 3.0)

    def static(self, scale: float) -> dict:
        key = round(scale, 3)
        if key in self._static:
            return self._static[key]
        w, h = int(round(K.MAP[2] * scale)), int(round(K.MAP[3] * scale))
        g = K.fit_grid(self.place["box"], w, h)
        inside = np.nan_to_num(g.sample(self.inside.astype(np.float32), self.lat, self.lon, order=1), nan=0.0)
        lines, credits = K.boundary_layer(g, self.place, self.boundaries, k=scale, log=self.log)
        for c in credits:
            if c != "Natural Earth" and f"Boundaries: {c}" not in self.credits:
                self.credits.append(f"Boundaries: {c}")
        geom = None
        if self.place["kind"] == "country":
            from .population import _geometry

            geom = _geometry(self.place["iso"])
        pts = [(n, x / scale, y / scale) for n, x, y in K.places(g, 6, 150 * scale, 80 * scale, geom)]
        st = dict(grid=g, ground=g.ground(), inside=inside, lines=lines, places=pts, fields={})
        self._static[key] = st
        return st

    def _field(self, st, i):
        if i not in st["fields"]:
            if len(st["fields"]) > 3:
                st["fields"].pop(next(k for k in st["fields"] if k != 0))
            st["fields"][i] = np.nan_to_num(st["grid"].sample(self.stack[i], self.lat, self.lon, order=1), nan=0.0).astype(np.float32)
        return st["fields"][i]

    def draw(self, pos: float, path, scale: float = 1.0):
        from .population import _glow_cmap, _relabel

        st = self.static(scale)
        i = int(np.clip(np.floor(pos), 0, self.steps - 1))
        t = float(pos - i)
        d = self._field(st, i) if (t < 1e-6 or i + 1 >= self.steps) else self._field(st, i) * (1 - t) + self._field(st, i + 1) * t
        img = st["ground"].copy() * 0.8
        if self.view == "change":
            v = np.clip((d - self._field(st, 0)) / 40.0, -1, 1)
            img = C.over(img, K.dark_diverging()(0.5 + 0.5 * v)[..., :3].astype(np.float32), np.clip(np.abs(v) * 4, 0, 1) * 0.96)
        else:
            core = np.clip(d / 63.0, 0, 1) ** 0.8
            halo = np.clip(C.ndi.gaussian_filter(d, 4 * scale) / 40.0, 0, 1)
            lum = np.clip(0.85 * core + 0.35 * halo, 0, 1)
            img = np.clip(img * (1 - 0.8 * lum[..., None]) + _glow_cmap()(lum)[..., :3].astype(np.float32) * lum[..., None] * 1.05, 0, 1)
        dim = (1 - st["inside"])[..., None]
        img = img * (1 - 0.55 * dim) + C.rgb(C.BG) * 0.55 * dim
        img = K.put(img, st["lines"])
        fig, ax = C.canvas(K.W, K.H, scale=scale)
        K.header(ax, self.title, self.subtitle)
        C.show(ax, img, K.MAP[0], K.MAP[1], K.MAP[2], K.MAP[3])
        K.map_frame(ax)
        K.label_places(ax, st["places"])
        year = float(np.interp(pos, np.arange(self.steps), self.years))
        y = K.clock(ax, f"{year:.0f}", "VIIRS, converted to the DMSP scale" if year >= 2013.5 else "DMSP-OLS, calibrated between satellites")
        idx = float(np.interp(pos, np.arange(self.steps), self.index))
        y = K.counter(ax, f"{idx / 100:.1f} ×", f"the light of {self.years[0]}: all lit cells of the map added up", y + 6)
        lit = float(np.interp(pos, np.arange(self.steps), self.lit))
        y = K.counter(ax, f"{lit * 100:.0f} %", f"of the land is lit (brighter than {LIT} on the 0 to 63 scale)", y)
        K.bar_chart(ax, y + 64, 150, [str(v) if j % 2 == 0 else "" for j, v in enumerate(self.years)], self.index, pos,
                    f"Sum of lights ({self.years[0]} = 100)", fmt="{:.0f}")
        yb = y + 64 + 150 + 70
        if self.view == "change":
            K.colourbar(ax, yb, K.dark_diverging(), -40, 40, [-40, -20, 0, 20, 40], f"Brighter or darker than in {self.years[0]} (0 to 63 scale)", fmt="{:+g}")
        else:
            K.colourbar(ax, yb, _glow_cmap(), 0, 63, [], "Light on the 0 to 63 scale (63 = the scale is full)")
            _relabel(ax, yb, ["0", "7", "20", "40", "63"], [0, 7 / 63, 20 / 63, 40 / 63, 1.0])
        K.notes(ax, [("note", "Not literal: this is a yearly composite on a 0 to 63 scale, not a photograph, and city centres stop at 63. "
                      "Two kinds of satellite are joined at 2013/2014, so small changes across that year mean little. "
                      "Between two pictures the map is blended."),
                     ("data", "; ".join(self.credits))], size=15)
        return K.finish(fig, ax, path, self.author)
