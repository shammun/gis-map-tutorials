"""Population change: where the people of a country live, epoch by epoch, 1975 to 2030.

Data: GHS-POP R2023A, the Global Human Settlement Layer population grid of the European Commission's Joint Research
Centre (CC BY 4.0; Schiavina, Freire, Carioli and MacManus, 2023). People per 30-arc-second cell (about 1 km), every
five years from 1975 to 2030; 2025 and 2030 are projections. No key and no account: the 10-degree tiles are read from
the JRC open-data server, and the two ready-made countries ship with this repository as small reduced files.

Three views of the same grid:
  relief   people per km2 as lit terraces (height and colour are the same number) and a counter of the people
  glow     the same number as light: dense places add up to bright cores
  change   more or fewer people per km2 than in the first epoch, on a diverging colour scale centred on zero
"""
from __future__ import annotations

import io
import zipfile

import numpy as np

from .native_look import col as _nl_col

from . import core as K
from ..styles import common as C

TITLE = "Population change"
EPOCHS = tuple(range(1975, 2031, 5))
PROJECTED = (2025, 2030)                               # GHSL R2023A: projections, not estimates
TILE = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/GHS_POP_E{y}_GLOBE_R2023A_4326_30ss/V1-0/tiles/"
        "GHS_POP_E{y}_GLOBE_R2023A_4326_30ss_V1_0_R{r}_C{c}.zip")
LEFT0, TOP0, CELL, NT = -180.00791696110349, 89.09958341912108, 10.0 / 1200.0, 1200      # the tile grid (WGS84)
SHIPPED = {"BGD": "population_BGD.npz", "NGA": "population_NGA.npz"}
BANDS = np.array([1, 10, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 25000], float)     # people per km2: the terrace edges
CREDIT = "Population: GHS-POP R2023A, European Commission, Joint Research Centre (CC BY 4.0)"
URBAN = 1500.0                                         # people per km2: the density of a city in the Degree of Urbanisation

PARAMS = {
    "country": dict(default="Bangladesh", help="the country (name or ISO code)"),
    "point": dict(default="", help='or a point "lat, lon": a map box round it (not cut to a country)'),
    "span": dict(default=6.0, help="height of the map box round a point, in degrees"),
    "view": dict(default="relief", help="how the grid is drawn", choices=["relief", "glow", "change"]),
    "years": dict(default="1975-2030", help="first and last epoch (1975 to 2030)"),
    "every": dict(default=5, help="years between epochs: 5, 10 or 15 (fewer epochs = fewer downloads)"),
    "boundaries": dict(default="default", help="boundary lines: default (country + districts), none, country, admin1, admin2, admin3"),
}
PRESETS = {
    "bangladesh": dict(title="Where the people of Bangladesh live, 1975 to 2030",
                       blurb="People per km² as lit terraces, every five years: the plain fills in and Dhaka rises.",
                       params=dict(country="Bangladesh", view="relief")),
    "nigeria": dict(title="Where the people of Nigeria live, 1975 to 2030",
                    blurb="Lagos, Kano and the south-east grow into ridges while the count passes 200 million.",
                    params=dict(country="Nigeria", view="relief")),
    "bangladesh_change": dict(title="Bangladesh: more or fewer people per km² than in 1975",
                              blurb="A change map centred on zero: orange where people were added, blue where there are fewer.",
                              params=dict(country="Bangladesh", view="change")),
}


def listing() -> str:
    return ("Epochs: " + ", ".join(str(e) for e in EPOCHS) + " (2025 and 2030 are projections).\n"
            "Shipped (no download): " + ", ".join(SHIPPED) + ". Any other country or point reads 10-degree tiles from the JRC\n"
            "(5 to 10 MB per tile and epoch; needs the package rasterio).")


# ------------------------------------------------------------------------------------------------------------- the data
def _tile(year: int, r: int, c: int, log=print) -> np.ndarray | None:
    """One 10-degree tile (1200 x 1200 cells, people per cell); ``None`` where the JRC has no tile (open sea)."""
    try:
        p = K.fetch(TILE.format(y=year, r=r, c=c), f"ghsl/E{year}_R{r}_C{c}.zip", 12, f"GHS-POP {year} tile R{r} C{c}", log)
    except OSError as err:
        if "404" in str(err):
            return None
        raise
    try:
        import rasterio
        from rasterio.io import MemoryFile
    except ImportError as err:
        raise ImportError("reading GHSL tiles needs rasterio: pip install rasterio") from err
    with zipfile.ZipFile(p) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".tif"))
        with MemoryFile(z.read(name)) as mem, mem.open() as ds:
            a = ds.read(1).astype(np.float32)
            if ds.nodata is not None:
                a[a == ds.nodata] = 0
    a[~np.isfinite(a) | (a < 0)] = 0
    return a


def _window(box, year: int, factor: int, log=print) -> np.ndarray:
    """People per cell of the box (west, east, south, north) for one epoch, cells summed in blocks of ``factor``."""
    west, east, south, north = box
    c0, c1 = int(np.floor((west - LEFT0) / CELL)), int(np.ceil((east - LEFT0) / CELL))
    r0, r1 = int(np.floor((TOP0 - north) / CELL)), int(np.ceil((TOP0 - south) / CELL))
    ny, nx = (r1 - r0) // factor * factor, (c1 - c0) // factor * factor
    out = np.zeros((ny, nx), np.float32)
    for tr in range(r0 // NT, (r0 + ny - 1) // NT + 1):
        for tc in range(c0 // NT, (c0 + nx - 1) // NT + 1):
            if not (0 <= tr < 18 and 0 <= tc < 36):
                continue
            a = _tile(year, tr + 1, tc + 1, log)
            if a is None:
                continue
            ys, xs = max(r0, tr * NT), max(c0, tc * NT)
            ye, xe = min(r0 + ny, (tr + 1) * NT), min(c0 + nx, (tc + 1) * NT)
            out[ys - r0:ye - r0, xs - c0:xe - c0] = a[ys - tr * NT:ye - tr * NT, xs - tc * NT:xe - tc * NT]
    return out.reshape(ny // factor, factor, nx // factor, factor).sum(axis=(1, 3))


def _geometry(iso: str):
    """The country's outline at 1:10m (Natural Earth), so that the coast keeps its people."""
    from .. import boundaries as B

    for r in B._shapes("10m", "cultural", "admin_0_countries").records():
        if r.attributes["ADM0_A3"] == iso:
            return r.geometry
    return next(c["geom"] for c in K.countries() if c["iso"] == iso)


def build_grid(place: dict, epochs=EPOCHS, max_cells: int = 1100, log=print) -> dict:
    """The population grids of a place for every epoch, from the JRC tiles.

    Returns dict(pop (epochs, ny, nx) people per cell, lat (ny,) north first, lon (nx,), epochs, factor, inside (ny, nx)
    True inside the country outline (all True for a point map), box)."""
    import shapely

    west, east, south, north = place["box"]
    factor = int(np.ceil(max((east - west), (north - south)) / CELL / max_cells))
    from concurrent.futures import ThreadPoolExecutor

    c0, c1 = int(np.floor((west - LEFT0) / CELL)) // NT, int(np.ceil((east - LEFT0) / CELL) - 1) // NT
    r0, r1 = int(np.floor((TOP0 - north) / CELL)) // NT, int(np.ceil((TOP0 - south) / CELL) - 1) // NT
    jobs = [(y, r + 1, c + 1) for y in epochs for r in range(r0, r1 + 1) for c in range(c0, c1 + 1) if 0 <= r < 18 and 0 <= c < 36]
    K.disk_check(len(jobs) * 10e6, f"{len(jobs)} GHSL tiles")

    def get(job):                                                   # (several tiles at a time: the JRC server is slow)
        try:
            K.fetch(TILE.format(y=job[0], r=job[1], c=job[2]), f"ghsl/E{job[0]}_R{job[1]}_C{job[2]}.zip", 12, f"GHS-POP {job[0]} tile R{job[1]} C{job[2]}", log)
        except OSError:
            pass
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(get, jobs))
    stack = np.stack([_window(place["box"], y, factor, log) for y in epochs])
    c0, r0 = int(np.floor((west - LEFT0) / CELL)), int(np.floor((TOP0 - north) / CELL))
    step = CELL * factor
    lon = LEFT0 + c0 * CELL + (np.arange(stack.shape[2]) + 0.5) * step
    lat = TOP0 - r0 * CELL - (np.arange(stack.shape[1]) + 0.5) * step
    if place["kind"] == "country":
        geom = _geometry(place["iso"]).buffer(step * 0.75)          # (a coastal cell belongs to the country)
        shapely.prepare(geom)
        LON, LAT = np.meshgrid(lon, lat)
        inside = shapely.contains_xy(geom, LON, LAT)
    else:
        inside = np.ones(stack.shape[1:], bool)
    return dict(pop=stack, lat=lat, lon=lon, epochs=np.array(epochs), factor=np.array(factor), inside=inside, box=np.array(place["box"]))


def save_grid(d: dict, path) -> None:
    """Write a grid as a small file: sqrt-coded 16-bit counts (error below 0.1 % of a cell's people)."""
    code = np.clip(np.round(np.sqrt(d["pop"]) * 40.0), 0, 65535).astype(np.uint16)
    np.savez_compressed(path, code=code, lat=d["lat"].astype(np.float32), lon=d["lon"].astype(np.float32), epochs=d["epochs"],
                        factor=d["factor"], inside=d["inside"], box=d["box"],
                        source="GHS-POP R2023A, European Commission JRC, CC BY 4.0; people per cell = (code / 40) ** 2")


def load_grid(path) -> dict:
    with np.load(path, allow_pickle=False) as z:
        return dict(pop=(z["code"].astype(np.float32) / 40.0) ** 2, lat=z["lat"].astype(float), lon=z["lon"].astype(float),
                    epochs=z["epochs"], factor=z["factor"], inside=z["inside"], box=z["box"])


def grid(place: dict, epochs=EPOCHS, log=print) -> dict:
    """The grids of a place: the shipped file (all twelve epochs), else the cache, else built from the tiles of the
    epochs asked for (fewer epochs = fewer downloads)."""
    if place["kind"] == "country" and place["iso"] in SHIPPED:
        p = K.shipped(SHIPPED[place["iso"]], log)
        if p is not None:
            return load_grid(p)
    epochs = tuple(int(e) for e in epochs)
    folder = K.work() / "population"
    full = folder / f"{place['key']}.npz"
    if full.exists():
        return load_grid(full)
    f = full if epochs == EPOCHS else folder / f"{place['key']}_{'_'.join(str(e)[2:] for e in epochs)}.npz"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        log(f"reading the GHSL tiles of {place['name']} ({len(epochs)} epochs; cached afterwards)")
        save_grid(build_grid(place, epochs, log=log), f)
    return load_grid(f)


def cell_km2(lat: np.ndarray, step_deg: float) -> np.ndarray:
    """Area of a lat/lon cell in km2 (per row)."""
    return (111.195 * step_deg) ** 2 * np.cos(np.radians(lat))


# ------------------------------------------------------------------------------------------------------------ the scene
class Population(K.Scene):
    topic = "population"

    def __init__(self, country="Bangladesh", point="", span=6.0, view="relief", years="1975-2030", every=5, boundaries="default", log=print):
        self.place = K.resolve_place(country, point, span, None)
        if self.place["kind"] not in ("country", "point"):
            raise ValueError("population: give a country or a point")
        self.view, self.boundaries, self.log = view, boundaries, log
        y0, y1 = K.parse_years(years, EPOCHS[0], EPOCHS[-1])
        every = int(every)
        if every not in (5, 10, 15, 20, 25):
            raise ValueError("every must be 5, 10, 15, 20 or 25 years")
        first = min((e for e in EPOCHS if e >= y0), default=y0)
        want = tuple(e for e in EPOCHS if y0 <= e <= y1 and (e - first) % every == 0)
        g = grid(self.place, want, log)
        keep = [i for i, e in enumerate(g["epochs"]) if int(e) in want]
        if len(keep) < 2:
            raise ValueError(f"years = {years!r} with every = {every} leaves fewer than two epochs; the epochs are {EPOCHS[0]} to {EPOCHS[-1]} every 5 years")
        self.epochs = [int(g["epochs"][i]) for i in keep]
        self.pop = g["pop"][keep]
        self.lat, self.lon, self.inside = g["lat"], g["lon"], g["inside"]
        self.step = abs(float(self.lat[1] - self.lat[0]))
        self.area = cell_km2(self.lat, self.step)[:, None]
        self.dens = self.pop / self.area                               # people per km2
        self.totals = np.array([float(p[self.inside].sum()) for p in self.pop])
        self.urban = np.array([float(p[self.inside & (d >= URBAN)].sum()) for p, d in zip(self.pop, self.dens)]) / np.maximum(self.totals, 1)
        self.steps = len(self.epochs)
        self.poster_pos = float(self.epochs.index(2020)) if 2020 in self.epochs and view != "change" else float(self.steps - 1)
        self.cell_km = 111.195 * self.step
        name = self.place["name"]
        where = f"the people of {name}" if self.place["kind"] == "country" else f"people near {name}"
        if view == "change":
            self.title = f"{name}: more or fewer people per km² than in {self.epochs[0]}"
            self.subtitle = (f"Change of people per square kilometre since {self.epochs[0]}, in cells of about {self.cell_km:.0f} km. "
                             "Zero is dark; orange = more people, blue = fewer.")
        else:
            self.title = f"Where {where} live, {self.epochs[0]} to {self.epochs[-1]}"
            self.subtitle = (f"People per square kilometre in cells of about {self.cell_km:.0f} km, every {self.epochs[1] - self.epochs[0]} years"
                             + (": height and colour show the same number." if view == "relief" else ": more people, more light."))
        self.stem = f"population_{self.place['key']}_{view}"
        self._static = {}
        i20 = self.epochs.index(2020) if 2020 in self.epochs else self.steps - 1
        self.facts = dict(place=name, epochs=self.epochs, people_million={str(e): round(t / 1e6, 2) for e, t in zip(self.epochs, self.totals)},
                          share_above_1500_per_km2={str(e): round(float(u), 3) for e, u in zip(self.epochs, self.urban)},
                          cell_km=round(self.cell_km, 2), densest_cell_per_km2=round(float(self.dens[i20][self.inside].max())),
                          projections=[e for e in self.epochs if e in PROJECTED])
        self.credits = [CREDIT, "Coast, borders and places: Natural Earth (public domain)"]

    # -- what does not change from frame to frame
    def static(self, scale: float) -> dict:
        key = round(scale, 3)
        if key in self._static:
            return self._static[key]
        w, h = int(round(K.MAP[2] * scale)), int(round(K.MAP[3] * scale))
        g = K.fit_grid(self.place["box"], w, h)
        ground = g.ground()
        inside = g.sample(self.inside.astype(np.float32), self.lat, self.lon, order=1)
        inside = np.nan_to_num(inside, nan=0.0)
        lines, credits = K.boundary_layer(g, self.place, self.boundaries, k=scale, log=self.log)
        for c in credits:
            line = f"Boundaries: {c}"
            if c != "Natural Earth" and line not in self.credits:
                self.credits.append(line)
        geom = _geometry(self.place["iso"]) if self.place["kind"] == "country" else None
        pts = [(n, x / scale, y / scale) for n, x, y in K.places(g, 6, 150 * scale, 80 * scale, geom)]
        st = dict(grid=g, ground=ground, inside=inside, lines=lines, places=pts, fields={})
        self._static[key] = st
        return st

    def _field(self, st: dict, i: int) -> np.ndarray:
        """People per km2 of epoch i on the map's pixel grid."""
        if i not in st["fields"]:
            if len(st["fields"]) > 3:
                st["fields"].pop(next(iter(st["fields"])))
            f = st["grid"].sample(self.dens[i], self.lat, self.lon, order=1)
            st["fields"][i] = np.nan_to_num(f, nan=0.0).astype(np.float32)
        return st["fields"][i]

    def field(self, st: dict, pos: float) -> np.ndarray:
        i = int(np.clip(np.floor(pos), 0, self.steps - 1))
        t = float(pos - i)
        if t < 1e-6 or i + 1 >= self.steps:
            return self._field(st, i)
        return self._field(st, i) * (1 - t) + self._field(st, i + 1) * t

    def picture(self, st: dict, pos: float, scale: float) -> np.ndarray:
        """The map as RGB: ground, the population layer, the dimmed outside, the boundary lines."""
        d = self.field(st, pos)
        img = st["ground"].copy()
        if self.view == "relief":
            cmap = _relief_cmap()
            lev = np.interp(np.log10(np.maximum(d, 0.1)), np.log10(BANDS), np.arange(len(BANDS)), left=-1.0)
            lev = C.ndi.gaussian_filter(lev, 1.1 * scale)                  # (clean terraces: a cell alone does not make a step)
            band = np.clip(np.floor(lev), -1, len(BANDS) - 1)
            height = C.ndi.gaussian_filter(band, 1.0 * scale) + 0.25 * lev
            shade = C.hillshade(height, 315, 42, zfactor=2.4 / scale)
            rgb = cmap(np.clip((band + 0.5) / len(BANDS), 0, 1))[..., :3].astype(np.float32)
            rgb = np.clip(rgb * (0.50 + 0.72 * shade[..., None]), 0, 1)
            edge = np.abs(C.ndi.laplace(C.ndi.gaussian_filter(band, 0.6))) > 0.18
            rgb = rgb * (1 - 0.22 * edge[..., None])
            alpha = K.smoothstep((lev + 1.0) / 1.0)                    # fades in between 1 and 10 people per km2
            img = C.over(img, rgb, alpha * 0.97)
        elif self.view == "glow":
            v = C.ndi.gaussian_filter(d, 0.7 * scale)
            core = 1 - np.exp(-v / 2500.0)
            halo = 1 - np.exp(-C.ndi.gaussian_filter(d, 5 * scale) / 900.0)
            lum = np.clip(0.80 * core + 0.45 * halo + 0.10 * (1 - np.exp(-v / 150.0)), 0, 1)
            rgb = _glow_cmap()(lum)[..., :3].astype(np.float32)
            img = np.clip(img * (1 - 0.85 * lum[..., None]) + rgb * lum[..., None] * 1.05, 0, 1)
        else:
            base = self._field(st, 0)
            diff = d - base
            v = np.sign(diff) * np.log10(1 + np.abs(diff) / 10.0) / np.log10(1 + CHANGE_MAX / 10.0)      # symmetric log, -1..1
            rgb = K.dark_diverging()(np.clip(0.5 + 0.5 * v, 0, 1))[..., :3].astype(np.float32)
            img = C.over(img, rgb, np.clip(np.abs(v) * 3.0, 0, 1) * 0.96)
        i, t = int(np.clip(np.floor(pos), 0, self.steps - 1)), float(pos - np.floor(pos))
        if self.view in ("relief", "glow") and t > 1e-6 and i + 1 < self.steps:      # the newly urban cells flash
            new = ((self._field(st, i + 1) >= URBAN) & (self._field(st, i) < URBAN)).astype(np.float32)
            new = np.clip(C.ndi.gaussian_filter(new, 0.8 * scale) * 1.6, 0, 1)
            img = C.over(img, C.rgb(C.AMBER), new * 0.9 * float(np.sin(np.pi * t)))
        dim = (1 - st["inside"])[..., None]
        img = img * (1 - 0.8 * dim) + C.rgb(C.PANEL) * 0.8 * dim
        return K.put(img, st["lines"])

    def draw(self, pos: float, path, scale: float = 1.0):
        st = self.static(scale)
        fig, ax = C.canvas(K.W, K.H, scale=scale)
        K.header(ax, self.title, self.subtitle)
        C.show(ax, self.picture(st, pos, scale), K.MAP[0], K.MAP[1], K.MAP[2], K.MAP[3])
        K.map_frame(ax)
        K.label_places(ax, st["places"])
        i = int(np.clip(np.floor(pos), 0, self.steps - 1))
        year = float(np.interp(pos, np.arange(self.steps), self.epochs))
        total = float(np.interp(pos, np.arange(self.steps), self.totals))
        proj = year > 2020.01
        y = K.clock(ax, f"{year:.0f}", "projection (GHSL), not a count" if proj else "estimate from censuses and built-up area (GHSL)")
        who = f"people inside the outline of {self.place['name']}" if self.place["kind"] == "country" else "people on this map"
        if self.view == "change":
            delta = total - self.totals[0]
            y = K.counter(ax, f"{'+' if delta >= 0 else '−'}{K.nice_number(abs(delta))}", f"{who}, compared with {self.epochs[0]}", y + 6)
        else:
            y = K.counter(ax, K.nice_number(total), who, y + 6)
        share = float(np.interp(pos, np.arange(self.steps), self.urban))
        y = K.counter(ax, f"{share * 100:.0f} %", f"of them in cells with more than {URBAN:,.0f} people per km²", y)
        colours = [(_nl_col("#8f7a4a") if e in PROJECTED else None) for e in self.epochs]
        K.bar_chart(ax, y + 64, 150, [str(e)[2:] if j % 2 else str(e) for j, e in enumerate(self.epochs)], self.totals / 1e6, pos,
                    "People (millions) by epoch; pale bars are projections", fmt="{:.0f} million", highlight=colours,
                    tick_every=1 if self.steps <= 6 else 2)
        yb = y + 64 + 150 + 70
        if self.view == "relief":
            cmap = _relief_cmap()
            nb = len(BANDS)
            K.colourbar(ax, yb, _banded(cmap, nb), 0, nb, [], "People per km² (each step is one terrace)")
            _relabel(ax, yb, [f"{int(BANDS[k]):,}" for k in range(0, nb, 2)], [k / nb for k in range(0, nb, 2)])
        elif self.view == "glow":
            K.colourbar(ax, yb, _glow_cmap(), 0, 1, [], "Brightness: people per km² (dense cells add up to bright cores)")
            _relabel(ax, yb, ["few", "about 1,000", "10,000 and more"], [0.0, 0.42, 1.0])
        else:
            K.colourbar(ax, yb, K.dark_diverging(), -1, 1, [], f"Change of people per km² since {self.epochs[0]}")
            lab = [-CHANGE_MAX, -1000, -100, 0, 100, 1000, CHANGE_MAX]
            _relabel(ax, yb, [f"{v:+,.0f}" if v else "0" for v in lab],
                     [0.5 + 0.5 * np.sign(v) * np.log10(1 + abs(v) / 10.0) / np.log10(1 + CHANGE_MAX / 10.0) for v in lab])
        not_literal = {"relief": "Not literal: the terraces are people per km², not the height of the ground.",
                       "glow": "Not literal: the light is people per km², not lamps seen from space.",
                       "change": "Not literal: the colour is a difference between two estimates, not a count of moves."}[self.view]
        K.notes(ax, [("note", not_literal + " Between two epochs the map is blended. 2025 and 2030 are projections."
                      + (" Land outside the country is dimmed." if self.place["kind"] == "country" else ""))]
                + [("data", "; ".join(self.credits))])
        return K.finish(fig, ax, path, self.author)


CHANGE_MAX = 10000.0                                   # people per km2 at the ends of the change scale


def _relief_cmap():
    from matplotlib import colormaps

    return colormaps["magma"].resampled(256)


def _glow_cmap():
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list("glow", [_nl_col("#1a1020"), _nl_col("#7a2a12"), _nl_col("#d9631c"), _nl_col("#f6b243"), _nl_col("#fff3c9")], N=256)


def _banded(cmap, n: int):
    """The colour map cut into n flat steps (the terraces)."""
    from matplotlib.colors import ListedColormap

    return ListedColormap([cmap((k + 0.5) / n) for k in range(n)])


def _relabel(ax, y: float, labels, fracs) -> None:
    """Tick labels of a side-panel colour bar at given fractions of its width."""
    x, w = K.SIDE[0], K.SIDE[2]
    for lab, f in zip(labels, fracs):
        px = x + w * float(f)
        ax.plot([px, px], [y + 16, y + 21], color=C.MUTED, lw=0.8, zorder=6)
        C.text(ax, px, y + 16 + 8 + 15.5, lab, 15.5, colour=C.INK, ha="left" if f < 0.04 else ("right" if f > 0.96 else "center"))


def build(log=print, **params) -> Population:
    return Population(log=log, **params)
