"""Economic activity: a World Bank indicator by country and year, as an animated map beside a bar-chart race.

Data: World Bank Open Data, World Development Indicators, read from the Indicators API (no key; CC BY 4.0). Any
indicator code works (``NY.GDP.PCAP.PP.KD``, ``EG.ELC.ACCS.ZS`` ...); six have short names here. The map colours each
country by its class, the race shows the ten highest (or lowest) countries of the map, and the line shows the middle
country (the median) with the same clock as the big year.

``indicator="night_lights"`` draws something else: the lights of a country at night, year by year, from the harmonised
DMSP + VIIRS night-light series of Li, Zhou, Zhao and Zhao (2020; figshare, CC BY 4.0; no key).
"""
from __future__ import annotations

import json

import numpy as np

from .native_look import col as _nl_col

from . import core as K
from ..styles import common as C

TITLE = "Economic activity and indicators"
API = "https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=20000&date=1960:2030"
CREDIT = "Indicator: World Bank Open Data, World Development Indicators (CC BY 4.0)"
#: short name -> code, what it is called on the frame, unit, class edges, number format
INDICATORS = {
    "gdp_per_person": dict(code="NY.GDP.PCAP.PP.KD", label="GDP per person", unit="international $ a year (PPP, constant prices)",
                           edges=[1000, 2000, 5000, 10000, 20000, 40000, 80000], fmt="${:,.0f}", log=True),
    "electricity": dict(code="EG.ELC.ACCS.ZS", label="People with electricity", unit="% of the population",
                        edges=[10, 20, 30, 40, 50, 60, 70, 80, 90, 99], fmt="{:.0f} %", log=False),
    "urban": dict(code="SP.URB.TOTL.IN.ZS", label="People living in towns and cities", unit="% of the population",
                  edges=[10, 20, 30, 40, 50, 60, 70, 80, 90], fmt="{:.0f} %", log=False),
    "life_expectancy": dict(code="SP.DYN.LE00.IN", label="Life expectancy at birth", unit="years",
                            edges=[45, 50, 55, 60, 65, 70, 75, 80], fmt="{:.1f} years", log=False),
    "internet": dict(code="IT.NET.USER.ZS", label="People using the Internet", unit="% of the population",
                     edges=[5, 10, 20, 30, 40, 50, 60, 70, 80, 90], fmt="{:.0f} %", log=False),
    "fertility": dict(code="SP.DYN.TFRT.IN", label="Births per woman", unit="births per woman",
                      edges=[1.5, 2.1, 3, 4, 5, 6, 7], fmt="{:.1f}", log=False),
}
#: a region that is a continent takes its countries from Natural Earth's continent, not from the map box
CONTINENTS = {"africa": "Africa", "europe": "Europe", "asia": "Asia", "north_america": "North America", "south_america": "South America",
              "oceania": "Oceania"}
PARAMS = {
    "indicator": dict(default="gdp_per_person", help="a short name (" + ", ".join(INDICATORS) + ", night_lights) or any World Bank indicator code",
                      choices=[*INDICATORS, "night_lights"], free=True),
    "region": dict(default="world", help="the map: " + ", ".join(K.REGIONS) + ", or a country (for night_lights)", choices=list(K.REGIONS), free=True),
    "point": dict(default="", help='night_lights only: a point "lat, lon" instead of a country'),
    "span": dict(default=8.0, help="night_lights only: height of the map box round a point, in degrees"),
    "years": dict(default="1990-latest", help='first and last year; "1990-latest" ends at the newest year with values (found when the map is made)'),
    "rank": dict(default="top", help="the race shows the ten highest (top) or lowest (bottom) countries", choices=["top", "bottom"]),
    "min_people": dict(default=1.0, help="leave countries with fewer people than this (millions) out of the race and the median"),
    "every": dict(default=4, help="night_lights only: years between the pictures"),
    "view": dict(default="glow", help="night_lights only: glow (the lights of each year) or change (last year minus first)", choices=["glow", "change"]),
    "boundaries": dict(default="default", help="boundary lines: default (country borders; districts on a night-lights country map), none, country, admin1, admin2"),
}
PRESETS = {
    "gdp_world": dict(title="GDP per person, country by country, 1990 to 2023",
                      blurb="Income per person in comparable dollars: the map brightens from East Asia to Eastern Europe while the race reorders.",
                      params=dict(indicator="gdp_per_person", region="world", years="1990-2023")),
    "electricity_africa": dict(title="Who has electricity: Africa, 2000 to 2023",
                               blurb="Share of people with electricity at home, with the ten countries where it is rarest.",
                               params=dict(indicator="electricity", region="africa", years="2000-2023", rank="bottom")),
    "lights_bangladesh": dict(title="Bangladesh at night, 1992 to 2024",
                              blurb="Lights seen from space, every four years: the glow spreads from Dhaka and Chattogram along the roads.",
                              params=dict(indicator="night_lights", region="Bangladesh", years="1992-2024", every=4)),
}


def listing() -> str:
    rows = [f"  {k:<16} {v['code']:<18} {v['label']} ({v['unit']})" for k, v in INDICATORS.items()]
    return "Indicators with a short name:\n" + "\n".join(rows) + "\n  night_lights     harmonised DMSP + VIIRS night lights, 1992 to 2024 (needs rasterio)\nAny other World Bank code works too."


# ------------------------------------------------------------------------------------------------------------- the data
def indicator(code: str, log=print) -> dict:
    """One indicator from the World Bank API: dict(name, years, iso3 -> values per year (NaN = no value), updated)."""
    name = f"worldbank/{K.month_key()}/{code}.json"         # (read again every month: "latest" never uses an older copy)
    doc = K.fetch_json(API.format(code=code), name, 6, f"World Bank indicator {code}", log)
    if not isinstance(doc, list) or len(doc) < 2 or not doc[1]:
        (K.work() / name).unlink(missing_ok=True)
        raise ValueError(f"the World Bank has no indicator with the code {code!r}")
    rows = doc[1]
    years = sorted({int(r["date"]) for r in rows if str(r["date"]).isdigit()})
    table: dict[str, np.ndarray] = {}
    for r in rows:
        iso = r.get("countryiso3code") or ""
        if not iso or r["value"] is None or not str(r["date"]).isdigit():
            continue
        table.setdefault(iso, np.full(len(years), np.nan))[years.index(int(r["date"]))] = float(r["value"])
    return dict(name=rows[0]["indicator"]["value"], years=np.array(years), table=table, updated=doc[0].get("lastupdated", ""))


def fill_gaps(v: np.ndarray) -> np.ndarray:
    """Fill the years without a value between two years with one (straight line); nothing before the first or after
    the last value."""
    ok = np.isfinite(v)
    if ok.sum() < 2:
        return v
    idx = np.arange(len(v))
    out = np.interp(idx, idx[ok], v[ok])
    out[: idx[ok][0]] = np.nan
    out[idx[ok][-1] + 1:] = np.nan
    return out


def index_raster(box, res: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[dict]]:
    """Which country every cell of a lat/lon raster belongs to (-1 = none): (index (ny, nx), lats, lons, countries).
    A lat/lon raster can be sampled through any projection without cutting polygons at its seams."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MPath

    west, east, south, north = box
    world = east - west > 200
    if world:
        west, east, south, north = -180.0, 180.0, -90.0, 90.0
    else:
        west, east, south, north = west - 6, east + 6, max(south - 6, -90), min(north + 6, 90)
    w, h = int(round((east - west) / res)), int(round((north - south) / res))
    fig = plt.figure(figsize=(w / 100, h / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(west, east)
    ax.set_ylim(south, north)
    ax.axis("off")
    fig.patch.set_facecolor("black")
    cs = K.countries("50m")
    for k, c in enumerate(cs):
        code = k + 1
        colour = ((code % 256) / 255.0, (code // 256) / 255.0, 1.0)
        for poly in getattr(c["geom"], "geoms", [c["geom"]]):
            if poly.bounds[2] < west or poly.bounds[0] > east or poly.bounds[3] < south or poly.bounds[1] > north:
                continue
            verts, codes = [], []
            for ring in [poly.exterior, *poly.interiors]:
                xy = np.asarray(ring.coords)[:, :2]
                verts.append(xy)
                codes += [MPath.MOVETO] + [MPath.LINETO] * (len(xy) - 2) + [MPath.CLOSEPOLY]
            ax.add_patch(PathPatch(MPath(np.concatenate(verts), codes), fc=colour, ec="none", antialiased=False))
    fig.canvas.draw()
    a = np.asarray(fig.canvas.buffer_rgba()).astype(np.int32)
    plt.close(fig)
    idx = np.where(a[..., 2] > 127, a[..., 0] + 256 * a[..., 1] - 1, -1)
    lats = north - (np.arange(h) + 0.5) * res
    lons = west + (np.arange(w) + 0.5) * res
    return idx, lats, lons, cs


# ------------------------------------------------------------------------------------------------------------ the scene
class Indicator(K.Scene):
    topic = "economy"

    def __init__(self, indicator="gdp_per_person", region="world", years="1990-latest", rank="top", min_people=1.0, boundaries="default",
                 log=print, **_unused):
        self.log, self.boundaries, self.rank, self.min_people = log, boundaries, rank, float(min_people)
        key = str(indicator).strip()
        self.spec = dict(INDICATORS.get(key.lower(), {}))
        code = self.spec.get("code", key.upper())
        data = globals()["indicator"](code, log)
        self.code, self.wb_name, self.updated = code, data["name"], data["updated"]
        self.place = K.resolve_place(None, None, 20, region)
        have = [int(y) for y in data["years"] if any(np.isfinite(v[list(data["years"]).index(y)]) for v in data["table"].values())]
        y0, y1 = K.parse_years(years, 1960, 2030)
        y0, y1 = max(y0, min(have)), min(y1, max(have))
        if y1 - y0 < 1:
            raise ValueError(f"{code} has values for {min(have)} to {max(have)}; years = {years!r} leaves fewer than two")
        sel = (data["years"] >= y0) & (data["years"] <= y1)
        self.years = [int(y) for y in data["years"][sel]]
        self.steps = len(self.years)
        west, east, south, north = self.place["box"]
        import shapely

        frame = shapely.box(west, south, east, north)
        self.countries = K.countries("50m")
        self.values = np.full((len(self.countries), self.steps), np.nan)
        self.filled = np.zeros_like(self.values, bool)
        self.in_view = np.zeros(len(self.countries), bool)
        for k, c in enumerate(self.countries):
            v = None
            for code3 in (c["iso_a3"], c["wb"], c["iso"]):
                if code3 in data["table"]:
                    v = data["table"][code3]
                    break
            main = max(getattr(c["geom"], "geoms", [c["geom"]]), key=lambda p: p.area)
            cont = CONTINENTS.get(self.place["key"])
            self.in_view[k] = (self.place["kind"] == "world" or (c["continent"] == cont if cont else frame.contains(main.representative_point())))
            if v is None:
                continue
            raw = v[sel]
            full = fill_gaps(v)[sel]
            self.values[k], self.filled[k] = full, np.isfinite(full) & ~np.isfinite(raw)
        self.big = np.array([c["pop"] >= float(min_people) * 1e6 for c in self.countries])
        self.pool = self.in_view & self.big & (np.isfinite(self.values).sum(axis=1) >= max(2, self.steps // 2))
        if self.pool.sum() < 3:
            raise ValueError(f"{code}: fewer than three countries of {self.place['name']} have values in {y0}-{y1}")
        self.median = np.nanmedian(self.values[self.pool], axis=0)
        if not self.spec:                                        # an indicator without a short name: classes from the data
            allv = self.values[self.in_view]
            lo, hi = np.nanpercentile(allv, [4, 96])
            is_log = bool(lo > 0 and hi / lo > 40)
            edges = np.geomspace(lo, hi, 7) if is_log else np.linspace(lo, hi, 8)[1:-1]
            mag = 10 ** np.floor(np.log10(np.abs(edges))) / 2
            self.spec = dict(code=code, label=self.wb_name.split("(")[0].strip(), unit=self.wb_name, log=is_log, fmt="{:,.3g}",
                             edges=sorted({float(np.round(e / m) * m) for e, m in zip(edges, mag)}))
        self.edges = np.array(self.spec["edges"], float)
        self.poster_pos = float(self.steps - 1)
        low = self.rank == "bottom"
        self.title = f"{self.spec['label']}: {self.place['name'].replace('The ', 'the ')}, {self.years[0]} to {self.years[-1]}"
        self.subtitle = f"World Bank indicator {code}: {self.wb_name}. One colour class per country and year."
        self.stem = f"economy_{K.slug(key)}_{self.place['key']}"
        self._static = {}
        last = self.values[:, -1]
        order = [k for k in np.argsort(last) if self.pool[k] and np.isfinite(last[k])]
        order = order if low else order[::-1]
        self.facts = dict(indicator=code, name=self.wb_name, years=[self.years[0], self.years[-1]], region=self.place["name"],
                          countries_with_values=int((self.in_view & np.isfinite(self.values).any(axis=1)).sum()),
                          median_first=round(float(self.median[0]), 2), median_last=round(float(self.median[-1]), 2),
                          race_last_year=[(self.countries[k]["short"], round(float(last[k]), 2)) for k in order[:10]],
                          world_bank_last_updated=self.updated, newest_year_with_values=int(max(have)),
                          data_version=f"World Bank API {code}, last updated {self.updated}; newest year with values {max(have)}", filled_values=int(self.filled[self.in_view].sum()))
        self.credits = [CREDIT, "Borders: Natural Earth (public domain)"]

    def timeline(self, fast, fps):
        per = (0.42 if self.steps > 25 else 0.6) if not fast else 0.25
        return K.steps_timeline(self.steps, fps, per * 0.75, per * 0.25, 1.2 if fast else 3.0)

    def cmap(self):
        from matplotlib import colormaps
        from matplotlib.colors import ListedColormap

        n = len(self.edges) + 1
        base = colormaps["viridis"]
        return ListedColormap([base(0.06 + 0.94 * k / (n - 1)) for k in range(n)])

    def static(self, scale: float) -> dict:
        key = round(scale, 3)
        if key in self._static:
            return self._static[key]
        w, h = int(round(K.MAP[2] * scale)), int(round(K.MAP[3] * scale))
        box = self.place["box"]
        world = self.place["kind"] == "world"
        g = K.fit_grid(box, w, h, proj="+proj=eqearth +lon_0=11" if world else None)
        span = box[1] - box[0]
        res = 0.1 if world else float(np.clip(span / (w * 1.6), 0.02, 0.1))
        idx, lats, lons, _cs = index_raster(box, res)
        pix = g.sample(idx.astype(np.float32), lats, lons, order=0, wrap=world)
        valid = np.isfinite(pix)
        pix = np.where(valid, pix, -1).astype(np.int32)
        lines, credits = K.boundary_layer(g, self.place, "country" if self.boundaries in ("default", "", None) else self.boundaries, k=scale, log=self.log)
        ground = np.broadcast_to(C.rgb(C.PANEL), (h, w, 3)).copy()
        ground[~valid] = C.rgb(C.BG)
        st = dict(grid=g, pix=pix, lines=lines, ground=ground)
        self._static[key] = st
        return st

    def at(self, pos: float) -> np.ndarray:
        """The value of every country at a position between two years (NaN where either year has none)."""
        i = int(np.clip(np.floor(pos), 0, self.steps - 1))
        t = float(pos - i)
        if t < 1e-6 or i + 1 >= self.steps:
            return self.values[:, i]
        return self.values[:, i] * (1 - t) + self.values[:, i + 1] * t

    def draw(self, pos: float, path, scale: float = 1.0):
        from matplotlib.patches import Rectangle

        st = self.static(scale)
        v = self.at(pos)
        cmap = self.cmap()
        cls = np.digitize(v, self.edges)                              # the class of every country
        table = np.concatenate([cmap(np.clip(cls, 0, len(self.edges)))[:, :3], [[0, 0, 0]]]).astype(np.float32)
        table[:-1][~np.isfinite(v)] = C.rgb(_nl_col("#2b3350"))                 # no value: grey-blue
        table[-1] = np.nan
        img = table[st["pix"]]
        img = np.where(np.isfinite(img), img, st["ground"])
        if self.place["kind"] != "world":                             # countries outside the region: dimmed
            out_tab = np.concatenate([~self.in_view, [False]])[st["pix"]]
            img = np.where(out_tab[..., None], C.rgb(C.LAND), img)
        img = K.put(img, st["lines"])
        fig, ax = C.canvas(K.W, K.H, scale=scale)
        K.header(ax, self.title, self.subtitle)
        C.show(ax, img, K.MAP[0], K.MAP[1], K.MAP[2], K.MAP[3])
        K.map_frame(ax)
        year = float(np.interp(pos, np.arange(self.steps), self.years))
        fmt = self.spec["fmt"]
        y = K.clock(ax, f"{year:.0f}")
        med = float(np.interp(pos, np.arange(self.steps), self.median))
        y = K.counter(ax, fmt.format(med), f"the middle country of the map: half of the {int(self.pool.sum())} countries with at least "
                      f"{self.big_text()} are above it", y + 4)
        # ---- the race: ten bars whose order glides from year to year
        x, w = K.SIDE[0], K.SIDE[2]
        low = self.rank == "bottom"
        C.text(ax, x, y + 22, ("The ten lowest" if low else "The ten highest") + f" ({self.spec['unit']})", 18, colour=C.MUTED)
        i = int(np.clip(np.floor(pos), 0, self.steps - 1))
        t = float(pos - i)

        def ranks(col):
            val = np.where(self.pool & np.isfinite(col), col, np.nan)
            order = np.argsort(np.where(np.isfinite(val), val if low else -val, np.inf), kind="stable")
            r = np.full(len(val), 99.0)
            r[order] = np.arange(len(val))
            r[~np.isfinite(val)] = 99.0
            return r
        r0, r1 = ranks(self.values[:, i]), ranks(self.values[:, min(i + 1, self.steps - 1)])
        r = r0 * (1 - K.smoothstep(t)) + r1 * K.smoothstep(t)
        y0, row = y + 38, 29.0
        scale_max = float(np.nanmax(np.where(self.pool[:, None], self.values, np.nan))) if not low else float(np.nanmax(self.edges)) * 1.02
        if low:
            scale_max = max(scale_max, float(np.nanmax(v[self.pool & (r < 10)])) * 1.05)
        for k in np.where(r < 10.0)[0]:
            if not np.isfinite(v[k]):
                continue
            a = float(np.clip(10.0 - r[k], 0, 1))
            yy = y0 + r[k] * row
            bw = max(2.0, (w - 290) * float(np.clip(v[k] / scale_max, 0, 1)))
            colour = cmap(int(np.clip(cls[k], 0, len(self.edges))))[:3]
            ax.add_patch(Rectangle((x + 200, yy + 4), bw, row - 8, fc=colour, ec="none", alpha=a, zorder=6))
            name = self.countries[k]["short"]
            C.text(ax, x + 192, yy + row * 0.70, name if len(name) <= 22 else name[:21] + ".", 16, colour=C.INK, ha="right", alpha=a)
            C.text(ax, x + 206 + bw, yy + row * 0.70, fmt.format(v[k]), 15, colour=C.INK, alpha=a)
        yl = y0 + 10 * row + 44
        K.line_chart(ax, yl, 84, np.arange(self.steps), self.median, pos, "The middle country, year by year", zero=False,
                     xticks=[(j, str(yy_)) for j, yy_ in enumerate(self.years) if j in (0, self.steps - 1) or (yy_ % 10 == 0 and 2 < j < self.steps - 3)])
        yb = yl + 84 + 62
        n = len(self.edges) + 1
        K.colourbar(ax, yb, cmap, 0, n, [], f"{self.spec['label']} ({self.spec['unit']}); grey = no value")
        from .population import _relabel

        short = (lambda e: f"{e / 1000:g}k" if e >= 1000 else f"{e:g}")
        _relabel(ax, yb, [short(e) for e in self.edges], [(k + 1) / n for k in range(len(self.edges))])
        K.notes(ax, [("note", "Not literal: a country is one colour, though the number differs inside it. Years with no value between two "
                      "known years are filled along a straight line; the glide between years is a blend."),
                     ("data", "; ".join(self.credits) + f". Read from the API; last updated {self.updated}.")], size=15)
        return K.finish(fig, ax, path, self.author)

    def big_text(self) -> str:
        return f"{self.min_people:g} million people" if self.min_people > 0 else "any number of people"


def build(log=print, **params):
    if str(params.get("indicator", "")).strip().lower() in ("night_lights", "lights", "nightlights"):
        from .lights import Lights

        return Lights(log=log, **params)
    p = dict(params)
    for k in ("point", "span", "every", "view"):
        p.pop(k, None)
    return Indicator(log=log, **p)
