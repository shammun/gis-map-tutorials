"""Animal movement: the tracks of tagged animals, glowing as they add up through one calendar year.

Data: published tracking studies of the Movebank Data Repository (movebank.org) that carry a CC0 public-domain
dedication and can be downloaded without an account. Each study keeps its own citation, printed on the frame. Every
tracked year of every animal is laid on one calendar (1 January to 31 December): the tracks accumulate as light, the
bright dots are the animals on that day of the year, and the bars show how far an animal travels a day in each month.
"""
from __future__ import annotations

import numpy as np

from . import core as K
from . import placenames as PN
from ..styles import common as C

TITLE = "Animal movement"
REPO = "https://datarepository.movebank.org/server/api/core/bitstreams/{id}/content"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH_START = np.array([0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365])
#: the studies: every one CC0 1.0, direct download from the Movebank Data Repository
STUDIES = {
    "turkey_vultures": dict(
        animal="turkey vultures", singular="vulture", species="Cathartes aura", file="d6a353a9-2291-4e2e-9323-5a39ed6976c2", mb=58,
        title="Turkey vultures across the Americas", doi="10.5441/001/1.46ft1k05", licence="CC0 1.0",
        cite="Bildstein, Barber and Bechard 2014, Movebank Data Repository, doi:10.5441/001/1.46ft1k05 (Dodge et al. 2014)",
        fast_km=100.0),
    "ospreys": dict(
        animal="ospreys", singular="osprey", species="Pandion haliaetus", file="d9c00b17-8072-41a1-a44c-1e7612ce9405", mb=23,
        title="Ospreys between North and South America", doi="10.5441/001/1.sv6335t3", licence="CC0 1.0",
        cite="Martell and Douglas 2019, Movebank Data Repository, doi:10.5441/001/1.sv6335t3 (Martell et al. 2001)",
        fast_km=100.0),
    "humpback_whales": dict(
        animal="humpback whales", singular="whale", species="Megaptera novaeangliae", file="aca1254b-7574-4677-a4d0-5fc23415859f", mb=8,
        title="Humpback whales of Australia's east coast", doi="10.5441/001/1.294", licence="CC0 1.0",
        cite="Andrews-Goff et al. 2023, Movebank Data Repository, doi:10.5441/001/1.294",
        fast_km=50.0),
}
PARAMS = {
    "study": dict(default="turkey_vultures", help="the tracking study", choices=list(STUDIES)),
    "years": dict(default="", help='keep only these years, for example "2005-2010" (empty = every tracked year)'),
    "months": dict(default="1-12", help='the part of the calendar to play, for example "8-12"'),
    "point": dict(default="", help='centre the map on a point "lat, lon" instead of on all the tracks'),
    "span": dict(default=40.0, help="height of the map round the point, in degrees"),
    "boundaries": dict(default="country", help="boundary lines: country or none", choices=["country", "none"]),
}
PRESETS = {
    "turkey_vultures": dict(title="A year of turkey vultures: tracks across the Americas",
                            blurb="Nineteen tagged birds, every tracked year on one calendar: the migrants pour through Central America in October and again in April.",
                            params=dict(study="turkey_vultures")),
    "humpback_whales": dict(title="A year of humpback whales: from the Great Barrier Reef to the Antarctic ice",
                            blurb="Satellite-tagged whales of Australia's east coast: north to breed in winter, south to feed in summer.",
                            params=dict(study="humpback_whales")),
    "ospreys": dict(title="A year of ospreys: from North America to the Amazon",
                    blurb="Satellite-tracked ospreys of 1995 to 2002 leave in September and return in March and April.",
                    params=dict(study="ospreys")),
}


def listing() -> str:
    return "Studies (all CC0 1.0, Movebank Data Repository):\n" + "\n".join(
        f"  {k:<16} {v['species']:<24} doi:{v['doi']} ({v['mb']} MB as published; a reduced copy ships with the repository)" for k, v in STUDIES.items())


# ------------------------------------------------------------------------------------------------------------- the data
def reduce_study(key: str, log=print) -> dict:
    """Download a study as published and keep one position a day for every animal.

    Rows that the owners hid or marked as outliers are dropped; where a study has model-estimated positions those are
    used; a day's position is the median of its fixes. Returns dict(animal (n,) index, names, day (days since
    1970-01-01), lat, lon)."""
    import pandas as pd

    s = STUDIES[key]
    p = K.fetch(REPO.format(id=s["file"]), f"animals/{key}.csv", s["mb"] * 1.2, f"Movebank study: {s['title']}", log)
    df = pd.read_csv(p, low_memory=False)
    df = df[df["visible"].astype(str).str.lower() == "true"]
    for col in ("manually-marked-outlier", "algorithm-marked-outlier"):
        if col in df:
            df = df[df[col].astype(str).str.lower() != "true"]
    if "modelled" in df and (df["modelled"].astype(str).str.lower() == "true").sum() > 0.2 * len(df):
        df = df[df["modelled"].astype(str).str.lower() == "true"]
    df = df.dropna(subset=["location-long", "location-lat"])
    t = pd.to_datetime(df["timestamp"])
    df = df.assign(day=(t.values.astype("datetime64[D]") - np.datetime64("1970-01-01")).astype(int),
                   who=df["individual-local-identifier"].astype(str))
    lon = df["location-long"].to_numpy(float)
    df = df.assign(ux=np.cos(np.radians(lon)), uy=np.sin(np.radians(lon)))            # (a median that is safe at the date line)
    daily = df.groupby(["who", "day"], sort=True).agg(lat=("location-lat", "median"), ux=("ux", "median"), uy=("uy", "median")).reset_index()
    names = sorted(daily["who"].unique())
    return dict(animal=daily["who"].map({n: i for i, n in enumerate(names)}).to_numpy(np.int16), names=np.array(names),
                day=daily["day"].to_numpy(np.int32), lat=daily["lat"].to_numpy(np.float32),
                lon=np.degrees(np.arctan2(daily["uy"], daily["ux"])).to_numpy(np.float32))


def load(key: str, log=print) -> dict:
    """The daily positions of a study: the reduced file shipped with the repository, else made from the download."""
    p = K.shipped(f"animals_{key}.npz", log)
    if p is None:
        p = K.work() / "animals" / f"animals_{key}.npz"
        if not p.exists():
            d = reduce_study(key, log)
            p.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(p, **d, source=f"{STUDIES[key]['cite']}; {STUDIES[key]['licence']}; one position a day (median of the day's fixes)")
    with np.load(p, allow_pickle=False) as z:
        return {k: z[k] for k in ("animal", "names", "day", "lat", "lon")}


def tracks(d: dict, years=None, max_gap: int = 6, max_km_day: float = 1300.0) -> list[dict]:
    """Cut the daily positions into tracks, one for each animal and calendar year: dict(name, year, doy, lat, lon).
    Days without a fix are filled along a straight line when the gap is at most ``max_gap`` days; longer gaps break
    the line. A step faster than ``max_km_day`` km a day (a bad fix) breaks it too."""
    out = []
    dates = d["day"].astype("datetime64[D]")
    year = dates.astype("datetime64[Y]").astype(int) + 1970
    doy = (dates - dates.astype("datetime64[Y]")).astype(int)
    for a in np.unique(d["animal"]):
        for y in np.unique(year[d["animal"] == a]):
            if years and not (years[0] <= y <= years[1]):
                continue
            m = (d["animal"] == a) & (year == y)
            dd, la, lo = doy[m].astype(float), d["lat"][m].astype(float), d["lon"][m].astype(float)
            if len(dd) < 5:
                continue
            lo = np.degrees(np.unwrap(np.radians(lo)))
            step = PN.km(la[:-1], lo[:-1], la[1:], lo[1:]) / np.maximum(np.diff(dd), 1)
            cut = np.where((np.diff(dd) > max_gap) | (step > max_km_day))[0] + 1
            for seg in np.split(np.arange(len(dd)), cut):
                if len(seg) < 3:
                    continue
                days = np.arange(dd[seg[0]], dd[seg[-1]] + 1)
                out.append(dict(name=str(d["names"][a]), year=int(y), doy=days, lat=np.interp(days, dd[seg], la[seg]), lon=np.interp(days, dd[seg], lo[seg])))
    return out


# ------------------------------------------------------------------------------------------------------------ the scene
class Animals(K.Scene):
    topic = "animals"

    def __init__(self, study="turkey_vultures", years="", months="1-12", point="", span=40.0, boundaries="country", log=print):
        self.log, self.boundaries, self.key = log, boundaries, study
        self.s = STUDIES[study]
        d = load(study, log)
        yr = K.parse_years(years, 1900, 2100) if str(years).strip() else None
        self.tracks = tracks(d, yr)
        if not self.tracks:
            raise ValueError(f"{study}: no tracks in years = {years!r}")
        import re

        mm = [int(v) for v in re.findall(r"\d+", str(months))] or [1, 12]
        m0, m1 = (mm[0], mm[0]) if len(mm) == 1 else (mm[0], mm[1])
        if not (1 <= m0 <= m1 <= 12):
            raise ValueError('months must look like "1-12" or "8-12" (first month, last month)')
        self.d0, self.d1 = int(MONTH_START[m0 - 1]), int(MONTH_START[m1]) - 1
        self.steps = self.d1 - self.d0 + 1
        self.n_animals = len({t["name"] for t in self.tracks})
        self.years_seen = (min(t["year"] for t in self.tracks), max(t["year"] for t in self.tracks))
        lon_all = np.concatenate([t["lon"] for t in self.tracks])
        self.lon_mid = float(np.median(lon_all))
        for t in self.tracks:                                           # keep every track on the same side of the date line
            t["lon"] = t["lon"] + 360.0 * np.round((self.lon_mid - np.median(t["lon"])) / 360.0)
        lat_all, lon_all = np.concatenate([t["lat"] for t in self.tracks]), np.concatenate([t["lon"] for t in self.tracks])
        pt = K.parse_point(point)
        if pt is not None:
            lon_c = pt[1] + 360.0 * np.round((self.lon_mid - pt[1]) / 360.0)
            box = K.point_box(pt[0], lon_c, float(span))
            name = f"round {abs(pt[0]):.1f}°{'N' if pt[0] >= 0 else 'S'}, {abs(pt[1]):.1f}°{'E' if pt[1] >= 0 else 'W'}"
        else:
            w, e = np.percentile(lon_all, [0.3, 99.7])
            s_, n = np.percentile(lat_all, [0.3, 99.7])
            px, py = max((e - w) * 0.10, 3.0), max((n - s_) * 0.08, 3.0)
            box, name = (w - px, e + px, max(s_ - py, -85), min(n + py, 85)), ""
        self.place = dict(kind="region", name=name, box=box, iso=None, point=pt, key=study)
        # ---- monthly travel: mean km a day of an animal with a track in that month
        km_sum, day_sum = np.zeros(12), np.zeros(12)
        for t in self.tracks:
            step = PN.km(t["lat"][:-1], t["lon"][:-1], t["lat"][1:], t["lon"][1:])
            mo = np.searchsorted(MONTH_START, t["doy"][1:], side="right") - 1
            np.add.at(km_sum, np.clip(mo, 0, 11), step)
            np.add.at(day_sum, np.clip(mo, 0, 11), 1)
            t["step"] = np.concatenate([[step[0] if len(step) else 0.0], step])
            t["total"] = float(step.sum())
        self.km_day = np.where(day_sum > 0, km_sum / np.maximum(day_sum, 1), np.nan)
        self.days_tracked = int(day_sum.sum())
        self.longest = max(self.tracks, key=lambda t: t["total"])
        self.title = f"A year of {self.s['animal']}: {self.n_animals} tagged animals, every tracked year on one calendar"
        self.subtitle = (f"{self.s['species']}, tracked {self.years_seen[0]} to {self.years_seen[1]}. "
                         "The lines glow where tracks pile up; the dots are the animals on this day of the year.")
        self.stem = f"animals_{study}" + (f"_{K.slug(str(years))}" if yr else "") + (f"_{self.place['key']}" if pt else "")
        self.poster_pos = float(self.steps - 1)
        peak = int(np.nanargmax(self.km_day))
        self.facts = dict(study=self.s["title"], doi=self.s["doi"], species=self.s["species"], animals=self.n_animals, animal_years=len(self.tracks),
                          tracked=list(self.years_seen), days_tracked=self.days_tracked,
                          km_a_day_by_month={m: (None if not np.isfinite(v) else round(float(v), 1)) for m, v in zip(MONTHS, self.km_day)},
                          busiest_month=MONTHS[peak], longest_track=dict(animal=self.longest["name"], year=self.longest["year"], km=round(self.longest["total"])))
        self.credits = [f"Tracks: {self.s['cite']}; {self.s['licence']}", "Coast and borders: Natural Earth (public domain)"]
        self._static = {}

    def timeline(self, fast, fps):
        return K.linear_timeline(self.steps, fps, (9.0 if fast else 19.0) * self.steps / 365.0 + 1.0, 1.5 if fast else 2.5)      # about 22 s for a year

    def static(self, scale: float) -> dict:
        key = round(scale, 3)
        if key in self._static:
            return self._static[key]
        w, h = int(round(K.MAP[2] * scale)), int(round(K.MAP[3] * scale))
        g = K.fit_grid(self.place["box"], w, h)
        lines, _credits = K.boundary_layer(g, self.place, self.boundaries, k=scale, log=self.log)
        # ---- every track as a dense string of points with the day it was laid down
        xs, ys, ds, ws = [], [], [], []
        for t in self.tracks:
            x, y = g.xy(t["lon"], t["lat"])
            n = len(x)
            if n < 2:
                continue
            seg = np.hypot(np.diff(x), np.diff(y))
            for j in range(n - 1):
                m = int(np.clip(np.ceil(seg[j] / 0.7), 1, 400))
                f = (np.arange(m) + 0.5) / m
                xs.append(x[j] + (x[j + 1] - x[j]) * f)
                ys.append(y[j] + (y[j + 1] - y[j]) * f)
                ds.append(t["doy"][j] + f)
                ws.append(np.full(m, max(seg[j], 0.35) / m))       # light per pixel of track; a resting animal still leaves a dot
            t["x"], t["y"] = x / scale, y / scale
        order = np.argsort(np.concatenate(ds))
        st = dict(grid=g, ground=g.ground(), lines=lines, x=np.concatenate(xs)[order], y=np.concatenate(ys)[order],
                  d=np.concatenate(ds)[order], w=np.concatenate(ws)[order].astype(np.float32),
                  places=[(n, x / scale, y / scale) for n, x, y in K.places(g, 7, 170 * scale, 80 * scale)])
        full = C.glow(np.c_[st["x"], st["y"]], st["w"], (h, w), core=1.0 * scale, halo=4.5 * scale, halo_gain=0.5)
        st["gain"] = 2.2 / max(float(np.percentile(full[full > 0], 99.0)), 1e-6)
        self._static[key] = st
        return st

    def draw(self, pos: float, path, scale: float = 1.0):
        st = self.static(scale)
        g = st["grid"]
        day = self.d0 + float(pos)
        n = int(np.searchsorted(st["d"], day, side="right"))            # the line is drawn up to the animal, never ahead of it
        lo = int(np.searchsorted(st["d"], self.d0, side="left"))
        buf = C.glow(np.c_[st["x"][lo:n], st["y"][lo:n]], st["w"][lo:n], (g.h, g.w), core=1.0 * scale, halo=4.5 * scale, halo_gain=0.5)
        lum = C.tone(buf, st["gain"])
        img = st["ground"] * 0.82
        img = np.clip(img * (1 - 0.7 * lum[..., None]) + _track_cmap()(lum)[..., :3].astype(np.float32) * lum[..., None], 0, 1)
        img = K.put(img, st["lines"])
        fig, ax = C.canvas(K.W, K.H, scale=scale)
        K.header(ax, self.title, self.subtitle)
        C.show(ax, img, K.MAP[0], K.MAP[1], K.MAP[2], K.MAP[3])
        K.map_frame(ax)
        K.label_places(ax, st["places"], size=16, colour="#b9c2d6", dot="#b9c2d6")
        # ---- the animals of this day: a dot, and a short tail of the last ten days
        here, moving = 0, 0
        for t in self.tracks:
            if not (t["doy"][0] <= day <= t["doy"][-1]):
                continue
            here += 1
            x, y = float(np.interp(day, t["doy"], t["x"])), float(np.interp(day, t["doy"], t["y"]))
            moving += float(np.interp(day, t["doy"], t["step"])) >= self.s["fast_km"]
            if not (0 < x < K.MAP[2] and 0 < y < K.MAP[3]):
                continue
            tail = (t["doy"] >= day - 10) & (t["doy"] <= day)
            tx, ty = np.append(t["x"][tail], x), np.append(t["y"][tail], y)
            ok = (tx > 0) & (tx < K.MAP[2]) & (ty > 0) & (ty < K.MAP[3])
            a = float(np.clip((day - t["doy"][0]) / 3.0, 0.15, 1.0) * np.clip((t["doy"][-1] - day) / 3.0 + 0.15, 0.15, 1.0))   # a dot fades in and out
            ax.plot(K.MAP[0] + tx[ok], K.MAP[1] + ty[ok], color="#fff6d8", lw=1.6, alpha=0.75 * a, zorder=7, solid_capstyle="round")
            ax.plot([K.MAP[0] + x], [K.MAP[1] + y], "o", ms=6.5, color="#fff6d8", mec="#0b1020", mew=0.8, alpha=a, zorder=8)
        lt = self.longest
        if lt["doy"][0] <= day <= lt["doy"][-1]:                           # the longest traveller: a ring and where it is now
            x, y = float(np.interp(day, lt["doy"], lt["x"])), float(np.interp(day, lt["doy"], lt["y"]))
            la, lon = float(np.interp(day, lt["doy"], lt["lat"])), float(np.interp(day, lt["doy"], lt["lon"]))
            if 0 < x < K.MAP[2] and 0 < y < K.MAP[3]:
                ax.plot([K.MAP[0] + x], [K.MAP[1] + y], "o", ms=19, mfc="none", mec=C.AMBER, mew=2.0, zorder=9)
                where = PN.now_over(la, ((lon + 180) % 360) - 180)
                lab = f"{self.s['singular'].capitalize()} “{lt['name']}”, {lt['year']}: {where['text']}"
                lab = lab if len(lab) < 64 else lab[:62] + "…"
                right = x < K.MAP[2] - 18 - len(lab) * 8.6
                C.halo(C.text(ax, K.MAP[0] + x + (18 if right else -18), K.MAP[1] + y - 16, lab, 17,
                              colour=C.AMBER, ha="left" if right else "right", zorder=10), 3.0)
        mo = int(np.clip(np.searchsorted(MONTH_START, day, side="right") - 1, 0, 11))
        dom = int(day - MONTH_START[mo]) + 1
        y0 = K.clock(ax, f"{dom} {MONTHS[mo]}", "day of the year; every tracked year is laid on this one calendar")
        y0 = K.counter(ax, f"{here} of {len(self.tracks)}", f"tracks have a position on this day ({self.n_animals} animals, {len(self.tracks)} animal-years)", y0 + 6)
        y0 = K.counter(ax, f"{moving:.0f}", f"of them travel more than {self.s['fast_km']:.0f} km a day now", y0)
        K.bar_chart(ax, y0 + 64, 150, [m[0] for m in MONTHS], np.nan_to_num(self.km_day), float(np.clip((day - 15.2) / 30.44, 0, 11)),
                    "How far one animal travels a day, by month (km)", fmt="{:.0f} km", grow=False)
        yb = y0 + 64 + 150 + 70
        K.colourbar(ax, yb, _track_cmap(), 0, 1, [], "Brightness: how much track passed here so far this year")
        from .population import _relabel

        _relabel(ax, yb, ["one track", "many tracks"], [0.0, 1.0])
        K.notes(ax, [("note", "Not literal: years are folded onto one calendar, so animals of different years fly together here. One position "
                      "a day; gaps of up to six days are joined by straight lines. A few tagged animals are not the whole species; a month without a bar had no tracked animal."),
                     ("data", "; ".join(self.credits))], size=15)
        return K.finish(fig, ax, path, self.author)


def _track_cmap():
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list("tracks", ["#0f2a33", "#136b6b", "#35b58a", "#c9ea8a", "#fffbe0"], N=256)


def build(log=print, **params) -> Animals:
    return Animals(log=log, **params)
