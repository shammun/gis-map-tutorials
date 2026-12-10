"""Earthquakes: every earthquake above a magnitude, added up as light, year after year.

Data: the ANSS Comprehensive Earthquake Catalog (ComCat) of the U.S. Geological Survey, read from its public event
service (no key; U.S. public domain). A reduced copy of the world's earthquakes of magnitude 5.5 and above since 1960
ships with the repository; any other choice (a lower magnitude for a country, a circle round a point) is read live.

The light is additive: every earthquake adds the same small dot, so the plate boundaries draw themselves from how
often the ground breaks there. The largest earthquakes get a ring when they happen and a name on the poster.
"""
from __future__ import annotations

import csv
import datetime as dt
import io

import numpy as np

from .native_look import col as _nl_col

from . import core as K
from . import placenames as PN
from ..styles import common as C

TITLE = "Earthquakes"
API = "https://earthquake.usgs.gov/fdsnws/event/1/{what}?format={fmt}&starttime={a}&endtime={b}&minmagnitude={m}&orderby=time-asc&eventtype=earthquake"
CREDIT = "Earthquakes: ANSS Comprehensive Catalog (ComCat), U.S. Geological Survey (public domain)"
SHIP = dict(name="quakes_m55_1960.npz", min_mag=5.5, first=1960)
LIMIT = 19000

PARAMS = {
    "region": dict(default="world", help="the map: " + ", ".join(K.REGIONS) + ", or a country", choices=list(K.REGIONS), free=True),
    "point": dict(default="", help='or a point "lat, lon": the earthquakes within radius_km of it'),
    "radius_km": dict(default=800.0, help="the radius round the point, in km"),
    "years": dict(default="1973-latest", help="first and last year (the further back, the fewer moderate earthquakes are on record)"),
    "min_magnitude": dict(default=6.0, help="the smallest magnitude to draw (5.5 and above come from the shipped file)"),
    "boundaries": dict(default="default", help="boundary lines: default (country borders; districts on a country map), none, country, admin1, admin2"),
}
PRESETS = {
    "world_m6": dict(title="Every earthquake of magnitude 6 and above, 1973 to 2026",
                     blurb="About 140 a year: the Pacific rim and the Alpine-Himalayan belt draw themselves in light.",
                     params=dict(region="world", min_magnitude=6.0, years="1973-2026")),
    "japan": dict(title="Japan: earthquakes of magnitude 5.5 and above, 1973 to 2026",
                  blurb="A country on four plates, with the March 2011 Tohoku earthquake and its aftershocks as one burst.",
                  params=dict(region="Japan", min_magnitude=5.5, years="1973-2026")),
    "sumatra": dict(title="Around Sumatra: earthquakes within 1,500 km of the 2004 rupture",
                    blurb="The Sunda trench before and after 26 December 2004.",
                    params=dict(point="3.3, 95.98", radius_km=1500.0, min_magnitude=5.5, years="1973-2026")),
}


def listing() -> str:
    return (f"Shipped: the world's earthquakes of magnitude {SHIP['min_mag']} and above since {SHIP['first']} (no download).\n"
            "Lower magnitudes and later days are read from the USGS event service in pieces of at most 20,000 events.")


# ------------------------------------------------------------------------------------------------------------- the data
def _query(a: dt.date, b: dt.date, m: float, extra: str, log=print) -> list[tuple]:
    """Events from a (inclusive) to b (exclusive); split in two when the service would refuse the size."""
    tag = f"{a}_{b}_{m:g}" + (("_" + K.slug(extra)) if extra else "")
    url = API.format(what="count", fmt="text", a=a, b=b, m=m) + extra
    try:
        n = int(K.fetch(url, f"quakes/count_{tag}.txt", 0.01, "an earthquake count", log=lambda *x: None).read_text().strip())
    except (OSError, ValueError):
        n = 0
    if n > LIMIT and (b - a).days > 2:
        mid = a + (b - a) / 2
        return _query(a, mid, m, extra, log) + _query(mid, b, m, extra, log)
    p = K.fetch(API.format(what="query", fmt="csv", a=a, b=b, m=m) + extra, f"quakes/{tag}.csv", max(0.2, n * 2.2e-4),
                f"USGS earthquakes {a} to {b}", log=lambda *x: None)
    rows = []
    for r in csv.DictReader(io.StringIO(p.read_text(encoding="utf-8"))):
        try:
            t = np.datetime64(r["time"].rstrip("Z"), "s")
            rows.append((t, float(r["latitude"]), float(r["longitude"]), float(r["depth"] or 0), float(r["mag"]), r.get("place") or ""))
        except (ValueError, KeyError):
            continue
    return rows


def catalogue(y0: int, y1: int, min_mag: float, extra: str = "", log=print) -> dict:
    """The earthquakes of y0..y1 at or above ``min_mag``: dict(time (datetime64[s]), lat, lon, depth, mag, place).
    ``extra`` is appended to the query (a box or a circle)."""
    today = dt.date.today()
    rows = []
    step = 10 if min_mag >= 6 else (4 if min_mag >= 5 else 1)
    for a in range(y0, y1 + 1, step):
        b = min(a + step, y1 + 1)
        end = dt.date(b, 1, 1)
        if end > today:
            end = today.replace(day=1)                               # (whole months: the cache file name stays the same for a month)
        if end <= dt.date(a, 1, 1):
            continue
        rows += _query(dt.date(a, 1, 1), end, min_mag, extra, log)
    if not rows:
        return dict(time=np.array([], "datetime64[s]"), lat=np.array([]), lon=np.array([]), depth=np.array([]), mag=np.array([]), place=np.array([], str))
    t, la, lo, de, ma, pl = zip(*rows)
    return dict(time=np.array(t, "datetime64[s]"), lat=np.array(la), lon=np.array(lo), depth=np.array(de), mag=np.array(ma), place=np.array(pl, str))


def save(d: dict, path) -> None:
    big = d["mag"] >= 7.0
    np.savez_compressed(path, time=d["time"].astype("datetime64[s]").astype(np.int64), lat=d["lat"].astype(np.float32), lon=d["lon"].astype(np.float32),
                        depth=d["depth"].astype(np.float32), mag=d["mag"].astype(np.float32), big=np.where(big)[0].astype(np.int32),
                        place=np.array([str(p) for p in d["place"][big]]), source=CREDIT)


def load(path) -> dict:
    with np.load(path, allow_pickle=False) as z:
        place = np.full(len(z["mag"]), "", dtype="U120")
        place[z["big"]] = z["place"]
        return dict(time=z["time"].astype("datetime64[s]"), lat=z["lat"].astype(float), lon=z["lon"].astype(float), depth=z["depth"].astype(float),
                    mag=z["mag"].astype(float), place=place)


def events(y0: int, y1: int, min_mag: float, box=None, circle=None, log=print) -> dict:
    """The earthquakes of a map. The shipped world file answers magnitude 5.5 and above up to its last day; anything
    else is read from the USGS (cached)."""
    d = None
    if min_mag >= SHIP["min_mag"] and y0 >= SHIP["first"]:
        p = K.shipped(SHIP["name"], log)
        if p is not None:
            d = load(p)
            last = d["time"].max().astype("datetime64[D]").astype(object)
            if y1 > last.year:                                       # newer years than the file holds: add them live
                try:
                    more = catalogue(last.year + 1, y1, max(min_mag, SHIP["min_mag"]), "", log)
                    d = {k: np.concatenate([d[k], more[k]]) for k in d}
                except OSError as err:
                    log(f"the newest earthquakes could not be read ({err}); the map ends on {last}")
    if d is None:
        extra = ""
        if circle is not None:
            extra = f"&latitude={circle[0]:.3f}&longitude={circle[1]:.3f}&maxradiuskm={circle[2]:.0f}"
        elif box is not None and box[1] - box[0] < 200:
            w, e = box[0], box[1]
            extra = f"&minlatitude={box[2]:.2f}&maxlatitude={box[3]:.2f}&minlongitude={w:.2f}&maxlongitude={e:.2f}"
        d = catalogue(y0, y1, min_mag, extra, log)
    yr = d["time"].astype("datetime64[Y]").astype(int) + 1970
    keep = (d["mag"] >= min_mag - 1e-6) & (yr >= y0) & (yr <= y1)
    if circle is not None:
        keep &= PN.km(circle[0], circle[1], d["lat"], d["lon"]) <= circle[2]
    elif box is not None and box[1] - box[0] < 200:
        mid = (box[0] + box[1]) / 2
        lon = (d["lon"] - mid + 180) % 360 - 180 + mid
        keep &= (lon >= box[0]) & (lon <= box[1]) & (d["lat"] >= box[2]) & (d["lat"] <= box[3])
    order = np.argsort(d["time"][keep])
    return {k: v[keep][order] for k, v in d.items()}


def short_place(place: str) -> str:
    """The USGS place text without its distance prefix ("94 km SSE of X, Japan" -> "near X, Japan")."""
    import re

    m = re.match(r"^\s*\d+\s*km\s+[NSEW]{1,3}\s+of\s+(.*)$", place)
    return ("near " + m.group(1)) if m else place


# ------------------------------------------------------------------------------------------------------------ the scene
class Quakes(K.Scene):
    topic = "quakes"

    def __init__(self, region="world", point="", radius_km=800.0, years="1973-latest", min_magnitude=6.0, boundaries="default", log=print):
        self.log, self.boundaries = log, boundaries
        self.mmin = float(min_magnitude)
        if not 2.5 <= self.mmin <= 8.5:
            raise ValueError("min_magnitude is between 2.5 and 8.5")
        pt = K.parse_point(point)
        self.circle = None
        if pt is not None:
            r = float(radius_km)
            self.circle = (pt[0], pt[1], r)
            self.place = K.resolve_place(None, pt, 2 * r / 111.0 * 1.12, None)
            self.place["name"] = f"within {r:,.0f} km of {abs(pt[0]):.1f}°{'N' if pt[0] >= 0 else 'S'}, {abs(pt[1]):.1f}°{'E' if pt[1] >= 0 else 'W'}"
        else:
            self.place = K.resolve_place(None, None, 20, region)
        this_year = dt.date.today().year
        y0, y1 = K.parse_years(years, 1900, this_year)
        if self.place["kind"] == "world" and self.mmin < 4.5:
            raise ValueError("for the whole world use min_magnitude 4.5 or more (there are too many smaller earthquakes for one map)")
        self.world = self.place["kind"] == "world"
        d = events(y0, y1, self.mmin, None if self.world else self.place["box"], self.circle, log)
        if len(d["mag"]) < 3:
            raise ValueError(f"fewer than three earthquakes of magnitude {self.mmin:g} and above here in {y0}-{y1}; lower min_magnitude")
        self.d = d
        self.y0, self.y1 = y0, y1
        self.last_day = d["time"].max().astype("datetime64[D]")
        self.t = (d["time"] - np.datetime64(f"{y0}-01-01", "s")).astype(float) / (365.2425 * 86400.0)      # years since the start
        self.span = float(min(y1 + 1 - y0, (np.datetime64(dt.date.today()) - np.datetime64(f"{y0}-01-01")).astype(float) / 365.2425))
        self.steps = int(np.ceil(self.span * 12)) + 1                  # one step a month
        yr = d["time"].astype("datetime64[Y]").astype(int) + 1970
        self.years = list(range(y0, y1 + 1))
        self.per_year = np.array([(yr == y).sum() for y in self.years], float)
        self.big = np.argsort(-d["mag"], kind="stable")[: 6]
        self.ring_mag = float(max(self.mmin + 1.0, np.sort(d["mag"])[-min(len(d["mag"]), 40)]))
        k = int(self.big[0])
        self.poster_pos = float(self.steps - 1)
        what = f"magnitude {self.mmin:g} and above"
        where = "the world" if self.world else self.place["name"]
        self.title = (f"Every earthquake of {what}, {y0} to {y1}" if self.world else f"Earthquakes of {what}: {where}, {y0} to {y1}")
        self.subtitle = "Each earthquake adds one dot of light, so the brightest places are where the ground breaks most often. Rings mark the largest."
        self.stem = f"quakes_{self.place['key']}_m{str(self.mmin).replace('.', 'p')}"
        self.facts = dict(place=where, years=[y0, y1], last_day=str(self.last_day),
                          data_version=f"USGS ComCat, read {dt.date.today()}; newest earthquake drawn {self.last_day}", min_magnitude=self.mmin, earthquakes=int(len(d["mag"])),
                          mean_per_year=round(float(len(d["mag"]) / self.span), 1),
                          busiest_year=dict(year=int(self.years[int(np.argmax(self.per_year))]), count=int(self.per_year.max())),
                          largest=[dict(magnitude=round(float(d["mag"][j]), 1), day=str(d["time"][j].astype("datetime64[D]")), place=str(d["place"][j]),
                                        lat=float(d["lat"][j]), lon=float(d["lon"][j])) for j in self.big])
        self.credits = [CREDIT, "Coast and borders: Natural Earth (public domain)"]
        self._static = {}

    def timeline(self, fast, fps):
        return K.linear_timeline(self.steps, fps, 9.0 if fast else 26.0, 1.5 if fast else 4.0)

    def static(self, scale: float) -> dict:
        key = round(scale, 3)
        if key in self._static:
            return self._static[key]
        w, h = int(round(K.MAP[2] * scale)), int(round(K.MAP[3] * scale))
        if self.world:
            g = K.fit_grid((-30.0, 330.0, -60.0, 82.0), w, h, proj="+proj=eqearth +lon_0=150")
            valid = g.valid()
        else:
            g = K.fit_grid(self.place["box"], w, h)
            valid = np.ones((h, w), bool)
        ground = g.ground()
        ground[~valid] = C.rgb(C.BG)
        lines, credits = K.boundary_layer(g, self.place, self.boundaries, k=scale, log=self.log)
        for c in credits:
            if c != "Natural Earth" and f"Boundaries: {c}" not in self.credits:
                self.credits.append(f"Boundaries: {c}")
        x, y = g.xy(self.d["lon"], self.d["lat"])
        st = dict(grid=g, ground=ground, lines=lines, x=np.nan_to_num(x, nan=-9.0), y=np.nan_to_num(y, nan=-9.0),
                  places=[] if self.world else [(n, px / scale, py / scale) for n, px, py in K.places(g, 6, 160 * scale, 80 * scale)])
        full = C.glow(np.c_[st["x"], st["y"]], np.ones(len(st["x"]), np.float32), (h, w), core=1.1 * scale, halo=5.0 * scale, halo_gain=0.55)
        st["gain"] = 2.4 / max(float(np.percentile(full[full > 0], 99.5)), 1e-6)
        if self.circle is not None:
            th = np.radians(np.arange(0, 361, 2))
            la0, lo0, r = self.circle
            lat = np.degrees(np.arcsin(np.sin(np.radians(la0)) * np.cos(r / 6371) + np.cos(np.radians(la0)) * np.sin(r / 6371) * np.cos(th)))
            lon = lo0 + np.degrees(np.arctan2(np.sin(th) * np.sin(r / 6371) * np.cos(np.radians(la0)), np.cos(r / 6371) - np.sin(np.radians(la0)) * np.sin(np.radians(lat))))
            cx, cy = g.xy(lon, lat)
            st["circle"] = (cx / scale, cy / scale)
        self._static[key] = st
        return st

    def draw(self, pos: float, path, scale: float = 1.0):
        st = self.static(scale)
        g = st["grid"]
        now = float(pos) / 12.0                                        # years since the start
        n = int(np.searchsorted(self.t, now, side="right"))
        buf = C.glow(np.c_[st["x"][:n], st["y"][:n]], np.ones(n, np.float32), (g.h, g.w), core=1.1 * scale, halo=5.0 * scale, halo_gain=0.55)
        lum = C.tone(buf, st["gain"])
        img = st["ground"] * 0.85
        img = np.clip(img * (1 - 0.75 * lum[..., None]) + _quake_cmap()(lum)[..., :3].astype(np.float32) * lum[..., None], 0, 1)
        img = K.put(img, st["lines"])
        fig, ax = C.canvas(K.W, K.H, scale=scale)
        K.header(ax, self.title, self.subtitle)
        C.show(ax, img, K.MAP[0], K.MAP[1], K.MAP[2], K.MAP[3])
        K.map_frame(ax)
        if st["places"]:
            K.label_places(ax, st["places"], size=16, colour=_nl_col("#b9c2d6"), dot=_nl_col("#b9c2d6"))
        if "circle" in st:
            ax.plot(K.MAP[0] + st["circle"][0], K.MAP[1] + st["circle"][1], color=C.MUTED, lw=1.0, ls=(0, (5, 5)), zorder=5)
        d = self.d
        px, py = st["x"] / scale, st["y"] / scale
        final = pos >= self.steps - 1 - 1e-6
        # ---- rings: a large earthquake rings for a year, then leaves a small circle
        for j in np.where((d["mag"][:n] >= self.ring_mag))[0]:
            age = now - self.t[j]
            if not (0 < px[j] < K.MAP[2] and 0 < py[j] < K.MAP[3]):
                continue
            size = 5 + (d["mag"][j] - self.ring_mag + 0.5) * 9
            ax.plot([K.MAP[0] + px[j]], [K.MAP[1] + py[j]], "o", ms=size * 0.55, mfc="none", mec=_nl_col("#fff3c9"), mew=1.0, alpha=0.75, zorder=7)
            if age < 1.0:
                ax.plot([K.MAP[0] + px[j]], [K.MAP[1] + py[j]], "o", ms=size * (0.6 + 2.4 * age), mfc="none", mec=C.INK, mew=2.0, alpha=float(1 - age), zorder=8)
        # ---- names: the largest so far; on the last frame the six largest
        shown = [j for j in self.big if j < n][: (6 if final else 1)]
        boxes = []
        for j in shown:
            x, y = px[j], py[j]
            if not (0 < x < K.MAP[2] and 0 < y < K.MAP[3]):
                continue
            day = d["time"][j].astype("datetime64[D]").astype(object)
            lab = f"M {d['mag'][j]:.1f} · {day.day} {['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][day.month - 1]} {day.year}"
            right = x < K.MAP[2] - 260
            ty = y - 16
            while any(abs(ty - by) < 24 and abs(x - bx) < 300 for bx, by in boxes):
                ty += 24
            boxes.append((x, ty))
            C.halo(C.text(ax, K.MAP[0] + x + (14 if right else -14), K.MAP[1] + ty, lab, 17, colour=C.AMBER, ha="left" if right else "right", zorder=10), 3.0)
        date = np.datetime64(f"{self.y0}-01-01") + np.timedelta64(int(min(now, self.span) * 365.2425), "D")
        date = min(date, self.last_day)
        do = date.astype(object)
        y = K.clock(ax, f"{do.year}", ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][do.month - 1])
        y = K.counter(ax, f"{n:,}", f"earthquakes of magnitude {self.mmin:g} and above so far, since {self.y0}", y + 6)
        if n:
            j = int(np.argmax(d["mag"][:n]))
            dj = d["time"][j].astype("datetime64[D]").astype(object)
            where = short_place(str(d["place"][j])) or PN.now_over(float(d["lat"][j]), float(d["lon"][j]))["text"]
            y = K.counter(ax, f"M {d['mag'][j]:.1f}", f"the largest so far: {dj.day}.{dj.month}.{dj.year}, {where}"[:110], y)
        yrs = np.array(self.years)
        lab = [str(v) if v % 10 == 0 else "" for v in yrs]
        K.bar_chart(ax, y + 64, 150, lab, self.per_year, float(np.clip(now - 0.5, 0, len(yrs) - 1)) if now < len(yrs) else len(yrs) - 1,
                    f"Earthquakes of magnitude {self.mmin:g} and above each year", fmt="{:.0f}")
        yb = y + 64 + 150 + 70
        K.colourbar(ax, yb, _quake_cmap(), 0, 1, [], "Brightness: how many earthquakes happened here so far")
        from .population import _relabel

        _relabel(ax, yb, ["one", "many"], [0.0, 1.0])
        K.notes(ax, [("note", "Not literal: a dot is far smaller than the fault that broke, and every earthquake adds the same light whatever its size. "
                      "The catalogue holds fewer moderate earthquakes in its early decades, when there were fewer instruments. The last year is not complete."),
                     ("data", "; ".join(self.credits) + f". The newest earthquake drawn: {self.last_day}.")], size=15)
        return K.finish(fig, ax, path, self.author)


def _quake_cmap():
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list("quakes", [_nl_col("#2a0f14"), _nl_col("#8a1f1a"), _nl_col("#e0531f"), _nl_col("#f8b84a"), _nl_col("#fff6d6")], N=256)


def build(log=print, **params) -> Quakes:
    return Quakes(log=log, **params)
