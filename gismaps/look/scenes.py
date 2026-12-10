"""gismaps.look.scenes: the maps of the Map Studio, each drawn in any theme with a choice of side chart and icon.

A scene knows its data, its map and what moves. ``scene.frame(t)`` draws the picture at film position ``t`` (0..1):
the still parts (ground, base map, title, credits) and the moving parts (tracks that draw from start to end with a
glowing head, the big date, the side chart). ``gismaps.look.render`` turns a scene into a poster, a film and a GIF.

Scenes (``SCENES``): animals, cyclones, storm, population, economy, vortex, quakes, air, river, pressure, sea_ice.
Each lists the charts and icons that make sense for it (``Scene.charts``, ``Scene.icons``).
"""
from __future__ import annotations

import numpy as np

from . import charts as CH
from . import icons as IC
from . import mapkit as MK
from . import sources as S
from . import themes as T
from . import track_draw as TD

ABBR = S.ABBR
MONTH_TICKS = {1: "Jan", 4: "Apr", 7: "Jul", 10: "Oct"}


def _dmy(d) -> str:
    o = np.datetime64(d, "D").astype(object)
    return f"{o.day} {ABBR[o.month - 1]} {o.year}"


def _year_of(d) -> int:
    return int(np.datetime64(d, "Y").astype(int) + 1970)


def _month_of(d) -> int:
    return int(np.datetime64(d, "M").astype(int) % 12 + 1)


class Scene:
    """Base class of a Map Studio scene.

    Parameters
    ----------
    theme : str or Theme
        The look (``gismaps.look.themes.names()``); None = the default dark look.
    chart : str, optional
        The side chart, one of ``self.charts`` (default ``self.default_chart``); "none" = no chart.
    icon : str, optional
        The icon on moving heads and in the key, one of ``self.icons``; "none" = no icon; "auto" = the scene's own.
    orientation : {"landscape", "portrait"}
    author : str or None
        The name in "Map created by <name>"; None or "" = no line.
    background, palette : str, optional
        Replace the theme's kind of ground / its data colours (see ``themes.get``).
    **params
        The scene's own choices (dataset, area, years, ...): see each scene's ``load``.
    """

    explorer = ""
    says = ""
    charts: tuple = ()
    icons: tuple = ()
    default_chart: str | None = None
    default_icon: str | None = None
    seconds = 12.0
    proj = "eq"
    res = "110m"
    land = True                  # draw the land fill of the base map (False: a field covers the map)
    land_alpha = 1.0             # opacity of the land fill (lower: a quiet ground under the data)
    PARAMS: dict = {}

    def __init__(self, theme=None, chart=None, icon=None, orientation="landscape", author=MK.AUTHOR, background=None,
                 palette=None, log=print, **params):
        self.theme = T.get(theme, background=background, palette=palette)
        self.orientation, self.author, self.log = orientation, author, log
        bad = [k for k in params if k not in self.PARAMS]
        if bad:
            raise TypeError(f"{self.explorer}: no choice named {', '.join(bad)}; the choices are {', '.join(self.PARAMS) or 'none'}")
        self.params = {k: v["default"] for k, v in self.PARAMS.items()}
        self.params.update({k: v for k, v in params.items() if v is not None})
        self.title, self.subtitle, self.kicker, self.credit_lines = "", "", "", []
        self.lon0 = 0.0
        self._cache: dict = {}
        self.load(**self.params)
        c = self.default_chart if chart in (None, "", "auto") else str(chart).lower()
        if c not in (*self.charts, "none"):
            raise ValueError(f"{self.explorer}: the chart {chart!r} does not fit this map; choose one of {', '.join(self.charts)} or none")
        self.chart = c
        i = self.default_icon if icon in (None, "", "auto") else str(icon).lower()
        if i not in (None, "none"):
            i = IC.name_of(i)
            if self.icons and i not in self.icons:
                raise ValueError(f"{self.explorer}: the icon {icon!r} does not fit this map; choose one of {', '.join(self.icons)} or none")
        self.icon = None if i in (None, "none") else i

    # ---- to be written by each scene
    def load(self, **params):
        raise NotImplementedError

    def moving(self, fr, mv, t):
        raise NotImplementedError

    def chart_draw(self, ax, t):
        pass

    def legend(self, fr):
        pass

    # ---- shared
    def view(self, fr):
        return MK.MapView(fr, self.box, self.proj, lon0=self.lon0)

    def still(self, fr, mv):
        mv.base(self.res, land=self.land, land_alpha=self.land_alpha)
        fr.ornament(frame=self.proj != "polar")
        fr.title(self.title, self.subtitle, self.kicker)
        fr.credits([*self.credit_lines, S.NE_CREDIT], self.author)
        self.legend(fr)

    def frame(self, t: float = 1.0, scale: float = 1.0, base=None):
        """The picture at film position ``t`` as a ``mapkit.Frame`` (``base``: the still parts already drawn)."""
        if base is None:                                   # the still parts first, as one picture; the rest is drawn on it
            base = self.still_image(scale)
        fr = MK.Frame(self.theme, self.orientation, scale, base=base)
        mv = self.view(fr)
        self.moving(fr, mv, float(np.clip(t, 0, 1)))
        if self.chart != "none":
            self.chart_draw(fr.inset(fr.rect("chart")), float(np.clip(t, 0, 1)))
        return fr

    def still_image(self, scale: float = 1.0) -> np.ndarray:
        """The still parts as an RGB array (drawn once for a film)."""
        fr = MK.Frame(self.theme, self.orientation, scale)
        self.still(fr, self.view(fr))
        img = fr.image()
        fr.close()
        return img

    def px(self, mv, key, lon, lat, wrap=True):
        """Design-pixel coordinates of a lon/lat path, remembered; a jump across the map edge breaks the line."""
        k = (key, self.orientation)
        if k not in self._cache:
            x, y = mv.xy(lon, lat)
            if wrap and len(x) > 1 and mv.proj == "eq":
                jump = np.abs(np.diff(x)) > mv.w * 0.5
                if jump.any():
                    x, y = x.astype(float).copy(), y.astype(float).copy()
                    x[1:][jump] = np.nan
            self._cache[k] = (x, y)
        return self._cache[k]

    def facts(self) -> dict:
        return dict(explorer=self.explorer, theme=self.theme.name, background=self.theme.bg_kind, palette=self.theme.palette,
                    chart=self.chart, icon=self.icon or "none", orientation=self.orientation, title=self.title,
                    subtitle=self.subtitle, credits=[*self.credit_lines, S.NE_CREDIT], **self.params)


# ------------------------------------------------------------------------------------------------------------ animals
class Animals(Scene):
    """Tagged animals travel: every track draws from its first day to its last, an icon riding its head."""

    explorer = "animals"
    says = "Tagged animals on their journeys (Movebank, CC0): whales, ospreys, vultures."
    charts = ("year_clock", "ridgeline", "rose", "timeline")
    default_chart = "year_clock"
    icons = IC.MOVERS
    icon_rule = "the animal of the dataset"
    seconds = 15.0
    res = "50m"
    PARAMS = {"dataset": dict(default="humpback_whales", choices=tuple(S.ANIMALS), help="which animals"),
              "years": dict(default="all", help='years of the tags, "2008-2011" or "all"')}

    def load(self, dataset, years):
        d = S.animals(dataset)
        tr = d["tracks"]
        ys = [1970 + int(t["day"][0] // 365.2425) for t in tr]
        y0, y1 = S.parse_years(years, min(ys), max(ys))
        tr = [t for t, y in zip(tr, ys) if y0 <= y <= y1]
        if not tr:
            raise ValueError(f"no {d['name'].lower()} were tagged in {years}")
        self.tracks = sorted(tr, key=lambda t: t["day"][0])
        self.d = d
        lon, lat = np.concatenate([t["lon"] for t in self.tracks]), np.concatenate([t["lat"] for t in self.tracks])
        self.box = S.auto_box(lon, lat, 0.08, 20.0)
        self.res = "50m" if self.box[1] - self.box[0] < 70 else "110m"
        day = np.concatenate([t["day"] for t in self.tracks])
        self.months = (np.datetime64("1970-01-01") + day.astype("timedelta64[D]")).astype("datetime64[M]").astype(int) % 12
        self.lat_all = lat
        self.default_icon = d["icon"]
        ya, yb = _year_of(np.datetime64("1970-01-01") + np.timedelta64(int(day.min()), "D")), _year_of(
            np.datetime64("1970-01-01") + np.timedelta64(int(day.max()), "D"))
        self.title = {"humpback_whales": "Where the humpbacks go", "ospreys": "The ospreys' flyway",
                      "turkey_vultures": "Vultures on the move"}[dataset]
        self.kicker = "animals on the move"
        self.subtitle = (f"{len(self.tracks)} tagged {d['name'].lower()}, {ya} to {yb}: one position a day, {d['where']}. "
                         f"Each path draws from its first day to its last.")
        self.credit_lines = [d["credit"]]
        n = len(self.tracks)
        self.overlap = 1 - min(1.0, (self.seconds / 1.6 - 1) / max(n - 1, 1))
        bear, lats = [], []
        for t in self.tracks:
            dx = np.diff(t["lon"]) * np.cos(np.radians(t["lat"][:-1])) * 111.2
            dy = np.diff(t["lat"]) * 111.2
            far = np.hypot(dx, dy) > 25
            bear.append((np.degrees(np.arctan2(dx[far], dy[far]))) % 360)
        self.bearings = np.concatenate(bear) if bear else np.zeros(0)

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        th = self.theme
        yy = fr.key(x, y + 26, [(self.icon or "line", th.head, f"one tagged {self.d['one']}, moving"), ("line", th.track, "the path it has taken")],
                    icon_size=34)
        fr.note(f"The tags did not all run at the same time: the paths are shown in the order they began.", y=yy + 12, size=19)

    def moving(self, fr, mv, t):
        n = len(self.tracks)
        paths = [self.px(mv, i, tr["lon"], tr["lat"]) for i, tr in enumerate(self.tracks)]
        f = TD.stagger(n, t, self.overlap)
        many = n > 60
        TD.draw_many(fr.ax, paths, f, self.theme, width=1.2 if many else 1.9, settled_alpha=0.5 if many else 0.72, icon=self.icon,
                     icon_size=40 if many else 46, clip=mv.clip_patch, head_size=0.9)
        act = np.nonzero(f > 0)[0]
        i = int(act[-1]) if len(act) else 0
        tr = self.tracks[i]
        day = tr["day"][min(len(tr["day"]) - 1, int(f[i] * (len(tr["day"]) - 1)))]
        self.now = np.datetime64("1970-01-01") + np.timedelta64(int(day), "D")
        o = self.now.astype(object)
        fr.big(f"{ABBR[o.month - 1]} {o.year}", f"{int((f > 0).sum())} of {n} {self.d['name'].lower()} on the map")

    def chart_draw(self, ax, t):
        th = self.theme
        if self.chart == "year_clock":
            o = self.now.astype(object)
            CH.year_clock(ax, np.bincount(self.months, minlength=12), th, hand=o.month - 1 + (o.day - 1) / 30.5, centre=ABBR[o.month - 1],
                          title="Positions recorded in each month", size=21)
        elif self.chart == "ridgeline":
            edges = np.linspace(self.lat_all.min(), self.lat_all.max(), 41)
            mid = (edges[:-1] + edges[1:]) / 2
            seas = [((11, 0, 1), "Dec-Feb"), ((2, 3, 4), "Mar-May"), ((5, 6, 7), "Jun-Aug"), ((8, 9, 10), "Sep-Nov")]
            rows = [np.convolve(np.histogram(self.lat_all[np.isin(self.months, m)], edges)[0], [0.25, 0.5, 0.25], "same") for m, _ in seas]
            ticks = np.round(np.linspace(mid[0], mid[-1], 4), -1)
            CH.ridgeline(ax, mid, rows, [s for _, s in seas], th, t=min(1, t * 1.25), title="Where they are, by season (latitude)", size=21,
                         xticks={v: f"{abs(v):.0f}°{'N' if v > 0 else 'S' if v < 0 else ''}" for v in ticks})
        elif self.chart == "rose":
            CH.rose(ax, self.bearings, theme=th, t=min(1, t * 1.25), title="Direction of a day's travel (towards)", size=21, toward=True)
        else:
            lat = np.array([self.lat_all[self.months == m].mean() if (self.months == m).any() else np.nan for m in range(12)])
            ok = np.isfinite(lat)
            CH.timeline(ax, np.arange(1, 13)[ok], lat[ok] - np.nanmin(lat), th, t=min(1, t * 1.25), title="Mean latitude through the year (degrees above its lowest)",
                        size=20, xticks=MONTH_TICKS, fill=True)


# ----------------------------------------------------------------------------------------------------------- cyclones
CLASSES = [(34, "storm, 34-63 kt"), (64, "64-95 kt"), (96, "96-136 kt"), (137, "137 kt and more")]


def _klass(peak) -> int:
    return int(np.searchsorted([64, 96, 137], peak, side="right"))


class Cyclones(Scene):
    """All tropical cyclones of a sea, year after year: each track draws along its path as its date comes."""

    explorer = "cyclones"
    says = "Every tropical cyclone of a sea since 1980 (IBTrACS)."
    charts = ("ridgeline", "year_clock", "waffle", "calendar", "timeline")
    default_chart = "ridgeline"
    icons = ("cyclone_nh", "cyclone_sh")
    icon_rule = "the cyclone symbol of the hemisphere"
    seconds = 18.0
    res = "50m"
    PARAMS = {"area": dict(default="bay_of_bengal", choices=tuple(S.AREAS), help="the sea"),
              "years": dict(default="1980-2025", help='"1980-2025"'),
              "min_wind": dict(default=34.0, help="lowest peak wind in knots inside the area (34, 64, 96)")}

    def load(self, area, years, min_wind):
        d = S.cyclones(area, years, float(min_wind))
        self.tr = d["tracks"]
        self.box, self.place = d["box"], d["place"]
        self.res = "50m" if self.box[1] - self.box[0] < 70 else "110m"
        self.y0, self.y1 = d["years"]
        self.t0 = np.datetime64(f"{self.y0}-01-01T00:00")
        self.t1 = np.datetime64(f"{self.y1 + 1}-01-01T00:00")
        span = (self.t1 - self.t0) / np.timedelta64(1, "m")
        self.start = np.array([(t["time"][0] - self.t0) / np.timedelta64(1, "m") for t in self.tr]) / span
        self.klass = np.array([_klass(t["peak"]) for t in self.tr])
        self.year = np.array([_year_of(t["time"][0]) for t in self.tr])
        self.month = np.array([_month_of(t["time"][0]) for t in self.tr])
        south = (self.box[2] + self.box[3]) / 2 < 0
        self.default_icon = "cyclone_sh" if south else "cyclone_nh"
        self.title = f"Storms of {self.place}"
        self.kicker = "tropical cyclones"
        self.subtitle = (f"{len(self.tr)} tropical cyclones, {self.y0} to {self.y1}. Each track draws along the storm's path when its "
                         f"date comes; the colour is the storm's highest wind.")
        self.credit_lines = [d["credit"]]
        self.draw_len = 0.65 / self.seconds                     # each track takes 0.65 s of film to draw

    def colours(self):
        th = self.theme
        seq = th.stops("seq")
        base = [seq[max(1, len(seq) // 2 - 1)], seq[len(seq) // 2 + 1], seq[-1], th.accent]
        return [T.mix(T.mix(th.bg, th.bg2, 0.5), base[0], 0.75), base[1], base[2], base[3]]

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        cols = self.colours()
        yy = fr.key(x, y + 26, [("line", cols[k], lab) for k, (_, lab) in enumerate(CLASSES)], size=20, gap=29)
        if self.icon:
            turn = "anticlockwise" if self.icon == "cyclone_nh" else "clockwise"
            hemi = "Northern" if self.icon == "cyclone_nh" else "Southern"
            fr.key(x, yy + 8, [(self.icon, self.theme.accent, f"a storm now; it turns {turn}")], size=20, icon_size=34)
            fr.note(f"(seen from above, {hemi} Hemisphere)", x=x + 48, y=yy + 36, size=17)

    def moving(self, fr, mv, t):
        cols = self.colours()
        paths = [self.px(mv, i, tr["lon"], tr["lat"]) for i, tr in enumerate(self.tr)]
        f = np.clip((t - self.start) / self.draw_len, 0, 1)
        if t >= 1:
            f[:] = 1
        heads = TD.draw_many(fr.ax, paths, f, self.theme, colours=[cols[k] for k in self.klass], width=1.25, settled_alpha=0.62,
                             clip=mv.clip_patch, head_size=0.75)
        if self.icon:
            spin = (1 if self.icon == "cyclone_nh" else -1) * 360 * 0.8 * self.seconds * t
            for i, hx, hy, _ in heads:
                if mv.x < hx < mv.x + mv.w and mv.y < hy < mv.y + mv.h:
                    IC.draw(fr.ax, self.icon, hx, hy, 40, colour=self.theme.accent, angle=spin, edge=T.mix(self.theme.bg, self.theme.bg2, 0.5),
                            edge_width=1.0, zorder=12, clip=mv.clip_patch)
        self.seen = f > 0
        now = self.t0 + np.timedelta64(int(t * ((self.t1 - self.t0) / np.timedelta64(1, "m"))), "m")
        self.now_year = min(_year_of(now), self.y1)
        fr.big(str(self.now_year), f"{int(self.seen.sum())} storms so far")

    def chart_draw(self, ax, t):
        th, seen = self.theme, self.seen
        if self.chart == "ridgeline":
            d0 = self.y0 // 10 * 10
            decs = list(range(d0, self.y1 + 1, 10))
            rows = []
            for dd in decs:
                m = seen & (self.year >= dd) & (self.year < dd + 10)
                c = np.bincount(self.month[m], minlength=13)[1:].astype(float)
                rows.append(np.convolve(np.r_[c[-1], c, c[0]], [0.25, 0.5, 0.25], "valid"))
            full = max(1.0, max(np.bincount(self.month[(self.year >= dd) & (self.year < dd + 10)], minlength=13)[1:].max() for dd in decs))
            CH.ridgeline(ax, np.arange(1, 13), np.array(rows), [f"{dd}s" for dd in decs], th, vmax=full * 0.9,
                         title="Storms by month of the year, decade by decade", size=20, xticks=MONTH_TICKS, overlap=1.5)
        elif self.chart == "year_clock":
            now_m = (t * (self.y1 + 1 - self.y0) % 1) * 12
            CH.year_clock(ax, np.bincount(self.month[seen], minlength=13)[1:] + 1e-9, th, hand=now_m if t < 1 else None, t=1,
                          title="Storms by month of the year", size=21, centre=str(self.now_year))
        elif self.chart == "waffle":
            unit = max(1, int(np.ceil(len(self.tr) / 120)))
            CH.waffle(ax, np.bincount(self.klass[seen], minlength=4), [c[1] for c in CLASSES], th, cols=12, unit=unit, colours=self.colours(),
                      title=f"Storms so far, by highest wind (one square = {unit})", size=20)
        elif self.chart == "calendar":
            yrs = np.arange(self.y0, self.y1 + 1)
            v = np.zeros((len(yrs), 12))
            np.add.at(v, (self.year[seen] - self.y0, self.month[seen] - 1), 1)
            full = np.zeros_like(v)
            np.add.at(full, (self.year - self.y0, self.month - 1), 1)
            v[yrs > self.now_year] = np.nan
            CH.calendar(ax, v, [str(y) for y in yrs], theme=th, title="Storms that began in each month", size=19, vmin=0, vmax=full.max(),
                        row_step=5 if len(yrs) > 20 else 2, gap=0.04)
        else:
            yrs = np.arange(self.y0, self.y1 + 1)
            c = np.bincount(self.year - self.y0, minlength=len(yrs)).astype(float)
            CH.timeline(ax, yrs, c, th, t=t, title="Storms in each year", size=20, xticks=[y for y in yrs if y % 10 == 0], xfmt="{:.0f}",
                        yticks=list(np.arange(0, c.max() + 1, max(1, int(c.max() // 3)))))


# -------------------------------------------------------------------------------------------------------------- storm
class Storm(Scene):
    """One named storm: its track draws from its first position to its last, coloured by wind, a cyclone symbol at its head."""

    explorer = "storm"
    says = "One named tropical cyclone, from its first position to its last (IBTrACS)."
    charts = ("gauge", "timeline")
    default_chart = "gauge"
    icons = ("cyclone_nh", "cyclone_sh")
    icon_rule = "the cyclone symbol of the hemisphere"
    seconds = 13.0
    res = "50m"
    PARAMS = {"name": dict(default="Amphan", help="the storm's name (since 1980)"),
              "year": dict(default=0, help="its year; 0 = the newest storm of that name")}

    def load(self, name, year):
        d = S.storm(name, int(year) or None)
        ok = np.isfinite(d["lon"]) & np.isfinite(d["lat"])
        self.d = {k: (v[ok] if isinstance(v, np.ndarray) else v) for k, v in d.items()}
        self.params["year"] = d["year"]
        self.box = S.auto_box(self.d["lon"], self.d["lat"], 0.22, 16.0)
        self.res = "50m" if self.box[1] - self.box[0] < 70 else "110m"
        self.default_icon = IC.cyclone_for(float(np.nanmean(self.d["lat"])))
        w = self.d["wind"]
        self.wind = np.where(np.isfinite(w) & (w > 0), w, np.nan)
        self.peak = float(np.nanmax(self.wind))
        ip = int(np.nanargmax(self.wind))
        kind = {"NI": "Cyclone", "SI": "Cyclone", "SP": "Cyclone", "WP": "Typhoon", "NA": "Hurricane", "EP": "Hurricane", "SA": "Cyclone"}.get(d["basin"], "Storm")
        self.title = f"{kind} {d['name']}, {d['year']}"
        self.kicker = "one storm"
        days = (self.d["time"][-1] - self.d["time"][0]) / np.timedelta64(1, "D")
        self.subtitle = (f"From {_dmy(self.d['time'][0])} to {_dmy(self.d['time'][-1])} ({days:.0f} days). Highest wind {self.peak:.0f} knots "
                         f"on {_dmy(self.d['time'][ip])}. The track draws from its first position to its last.")
        self.credit_lines = [d["credit"] + "; wind: the highest wind listed for each position"]
        self.hours = (self.d["time"] - self.d["time"][0]) / np.timedelta64(1, "h")

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        cm = self.theme.cmap("seq")
        top = max(140, int(np.ceil(self.peak / 20) * 20))
        self.vmax = top
        fr.colourbar(x, y + 40, w - 20, cm, 0, top, [0, 34, 64, 96, 137] if top > 137 else [0, 34, 64, 96], "wind along the track (knots)")
        if self.icon:
            turn = "anticlockwise" if self.icon == "cyclone_nh" else "clockwise"
            hemi = "Northern" if self.icon == "cyclone_nh" else "Southern"
            fr.key(x, y + 150, [(self.icon, self.theme.accent, f"the storm; it turns {turn}")], size=20, icon_size=36)
            fr.note(f"(seen from above, {hemi} Hemisphere)", x=x + 48, y=y + 178, size=17)

    def moving(self, fr, mv, t):
        from matplotlib.collections import LineCollection

        th = self.theme
        x, y = self.px(mv, "t", self.d["lon"], self.d["lat"])
        top = max(140, int(np.ceil(self.peak / 20) * 20))
        xs, ys, (hx, hy), hd = TD.partial(x, y, t)
        s = TD.lengths(x, y)
        k = len(xs) - 1
        segs = np.stack([np.c_[xs[:-1], ys[:-1]], np.c_[xs[1:], ys[1:]]], axis=1) if len(xs) > 1 else np.zeros((0, 2, 2))
        wv = np.nan_to_num(self.wind[: len(segs)], nan=20.0)
        if th.glow:
            fr.ax.add_collection(mv.clip(LineCollection(segs, colors=th.track, linewidths=14, alpha=0.10, capstyle="round", zorder=7)), autolim=False)
        fr.ax.add_collection(mv.clip(LineCollection(segs, colors=T.mix(th.bg, th.ink, 0.75), linewidths=7.5, capstyle="round", zorder=7.5)), autolim=False)
        fr.ax.add_collection(mv.clip(LineCollection(segs, colors=th.cmap("seq")(np.clip(wv / top, 0.08, 1)), linewidths=5.0, capstyle="round",
                                                    zorder=8)), autolim=False)
        fr.ax.scatter([x[0]], [y[0]], s=60, facecolor="none", edgecolor=th.ink, linewidths=1.8, zorder=9)
        ftime = np.interp(t * s[-1], s, self.hours) if s[-1] > 0 else 0.0
        self.now_h = float(ftime)
        self.now_wind = float(np.interp(ftime, self.hours[np.isfinite(self.wind)], self.wind[np.isfinite(self.wind)]))
        if t < 1:
            TD.draw_track(fr.ax, x, y, t, th, width=0.01, head=True, head_size=1.5, clip=mv.clip_patch, zorder=9)
        if self.icon:
            spin = (1 if self.icon == "cyclone_nh" else -1) * 360 * 0.7 * self.seconds * t
            IC.draw(fr.ax, self.icon, hx, hy, 76, colour=th.accent, angle=spin, edge=T.mix(th.bg, th.bg2, 0.5), edge_width=1.6, zorder=12,
                    clip=mv.clip_patch)
        now = self.d["time"][0] + np.timedelta64(int(ftime * 60), "m")
        o = now.astype("datetime64[h]").astype(object)
        fr.big(f"{o.day} {ABBR[o.month - 1]}", f"{o.year}, {o.hour:02d} UTC  ·  wind {self.now_wind:.0f} knots")

    def chart_draw(self, ax, t):
        th = self.theme
        if self.chart == "gauge":
            CH.gauge(ax, self.now_wind, 0, max(160, self.peak + 10), th, label="wind now (highest listed)", unit="knots",
                     bands=[(34, "34"), (64, "64"), (96, "96"), (137, "137")], size=22)
        else:
            ok = np.isfinite(self.wind)
            every = max(1, int(round(self.hours[-1] / 24 / 5)))
            day_ticks = {float(h): f"day {int(h // 24) + 1}" for h in np.arange(0, self.hours[-1], 24 * every)}
            CH.timeline(ax, self.hours[ok], self.wind[ok], th, t=self.now_h / max(self.hours[-1], 1e-9), title="Wind through the storm's life (knots)",
                        size=20, yticks=[0, 50, 100, 150] if self.peak > 100 else [0, 50, 100], bands=[(64, "64"), (96, "96"), (137, "137")],
                        xticks=day_ticks, unit="kt")


# --------------------------------------------------------------------------------------------------------- population
class Population(Scene):
    """People per square kilometre of a country, epoch by epoch, and the rank of its cities."""

    explorer = "population"
    says = "Where people live, 1975 to 2030 (GHS-POP), and how the cities rank."
    charts = ("bump", "slope", "sparklines", "dumbbell")
    default_chart = "bump"
    icons = ("building", "person")
    default_icon = "building"
    seconds = 13.0
    res = "50m"
    land_alpha = 0.4
    PARAMS = {"country": dict(default="BGD", choices=("BGD", "NGA"), help="the country (ISO code)"),
              "years": dict(default="1975-2030", help='first and last epoch, "1975-2030" (every 5 years)')}

    def load(self, country, years):
        d = S.population(country)
        y0, y1 = S.parse_years(years, int(d["epochs"][0]), int(d["epochs"][-1]))
        keep = (d["epochs"] >= y0) & (d["epochs"] <= y1)
        if keep.sum() < 2:
            raise ValueError("choose at least two epochs (they come every 5 years from 1975 to 2030)")
        self.d = d
        self.ep = d["epochs"][keep]
        self.den = d["density"][keep]
        self.cp = d["city_people"][:, keep] / 1e6
        self.box = d["box"]
        top = np.argsort(-self.cp[:, -1])[:8]
        self.top = top
        self.title = f"{d['name']} fills up"
        self.kicker = "population"
        self.subtitle = (f"People per square kilometre, {self.ep[0]} to {self.ep[-1]}, and the people living within "
                         f"{d['radius_km']:.0f} km of the centre of each large city.")
        self.credit_lines = [d["credit"]]
        self.levels = [1, 50, 200, 500, 1000, 2500, 10000, 50000]

    def _norm(self, v):
        lv = np.log10(self.levels)
        return np.clip((np.log10(np.maximum(v, 1e-3)) - lv[0]) / (lv[-1] - lv[0]), 0, 1)

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        th = self.theme
        cm = th.cmap("seq")
        n = len(self.levels) - 1
        from matplotlib.patches import Rectangle

        fr.text(x, y + 22, "people per square kilometre", 19, colour=th.muted)
        for k in range(n):
            fr.ax.add_patch(Rectangle((x + k * (w - 20) / n, y + 34), (w - 20) / n, 18, fc=cm(k / (n - 1)), ec=th.muted, lw=0.5, zorder=19))
            fr.text(x + k * (w - 20) / n, y + 76, f"{self.levels[k]:,}".replace(",", " "), 17)
        if self.icon:
            fr.key(x, y + 122, [(self.icon, th.ink, f"a city; the chart counts people within {self.d['radius_km']:.0f} km")], size=19, icon_size=30)
        fr.note("2025 and 2030 are projections.", y=y + 160, size=18)

    def moving(self, fr, mv, t):
        th = self.theme
        pos = t * (len(self.ep) - 1)
        i = min(int(pos), len(self.ep) - 2)
        u = pos - i
        den = self.den[i] * (1 - u) + self.den[i + 1] * u
        n = len(self.levels) - 1
        mv.raster(self._norm(den), self.d["lon"], self.d["lat"], th.cmap("seq"), 0, 1, levels=n, mask=self.d["inside"], zorder=3.4, step=2)
        self.pos = pos
        now = self.cp[:, i] * (1 - u) + self.cp[:, i + 1] * u
        for r, c in enumerate(self.top[:6]):
            name, la, lo = self.d["cities"][c]
            x, y = mv.xy(lo, la)
            if self.icon:
                IC.draw(fr.ax, self.icon, x, y - 4, 34, colour=th.ink, edge=T.mix(th.bg, th.bg2, 0.5), edge_width=1.4, zorder=13)
            else:
                fr.ax.scatter([x], [y], s=40, color=th.ink, zorder=13)
            fr.text(x + 22, y + 4, name, 21, role="bold", halo=T.mix(th.bg, th.bg2, 0.3), zorder=15)
        year = self.ep[i] + (self.ep[i + 1] - self.ep[i]) * u
        fr.big(f"{year:.0f}", f"{now[self.top[0]]:.1f} million within {self.d['radius_km']:.0f} km of {self.d['cities'][self.top[0]][0]}")

    def chart_draw(self, ax, t):
        th = self.theme
        names = [self.d["cities"][c][0] for c in self.top]
        val = self.cp[self.top]
        if self.chart == "bump":
            order = np.argsort(-self.cp, axis=0).argsort(axis=0) + 1          # rank among ALL listed cities
            CH.bump(ax, self.ep, order[self.top], names, th, t=t, title="Rank of the cities (people near the centre, millions)", size=19,
                    xticks=[e for e in self.ep if e % 20 == 0], xfmt="{:.0f}", values=val, highlight=range(6))
        elif self.chart == "slope":
            CH.slope(ax, val[:, 0], val[:, -1], names, th, t=t, left_label=str(self.ep[0]), right_label=str(self.ep[-1]), fmt="{:.1f}",
                     title="People near the centre (millions)", size=19)
        elif self.chart == "sparklines":
            CH.sparklines(ax, self.ep, val[:6], names[:6], th, t=t, fmt="{:.1f} M", title="People near the centre (millions)", size=20)
        else:
            cur = val[:, 0] + (np.array([np.interp(self.pos, np.arange(len(self.ep)), v) for v in val]) - val[:, 0])
            CH.dumbbell(ax, val[:, 0], cur, names, th, t=1, a_label=str(self.ep[0]), b_label="now", fmt="{:.1f}",
                        title="People near the centre (millions)", size=19)


# ------------------------------------------------------------------------------------------------------------ economy
class Economy(Scene):
    """One World Bank indicator on a map of a region, year by year, with the countries compared in the chart."""

    explorer = "economy"
    says = "A World Bank indicator for the countries of a region, year by year (no key)."
    charts = ("dumbbell", "slope", "bump", "sparklines")
    default_chart = "dumbbell"
    icons = ("coin", "factory", "person")
    default_icon = None
    seconds = 12.0
    res = "50m"
    land_alpha = 0.6
    PARAMS = {"indicator": dict(default="electricity", choices=tuple(S.INDICATORS), help="the indicator"),
              "region": dict(default="africa", choices=tuple(S.REGIONS), help="the region"),
              "years": dict(default="2000-2023", help='"2000-2023"')}

    def load(self, indicator, region, years):
        d = S.economy(indicator, region, years, log=self.log)
        self.d = d
        self.box = d["box"]
        v = d["values"]
        self.yrs = d["years"]
        change = v[:, -1] - v[:, 0]
        pick = np.argsort(-change)[:5].tolist() + np.argsort(change)[:3].tolist()
        self.pick = sorted(dict.fromkeys(pick), key=lambda i: -v[i, -1])[:9]
        self.title = f"{d['label']}: {d['place']}"
        self.kicker = "economy"
        self.subtitle = (f"{d['label']} ({d['unit']}), {self.yrs[0]} to {self.yrs[-1]}, for {len(d['codes'])} countries. "
                         f"The chart shows the countries that changed most and least.")
        self.credit_lines = [d["credit"]]
        lo, hi = d["limits"]
        self.lo, self.hi = lo, hi
        self.nlev = 5

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        from matplotlib.patches import Rectangle

        th = self.theme
        cm = th.cmap("seq")
        fr.text(x, y + 22, f"{self.d['label'].lower()} ({self.d['unit']})", 19, colour=th.muted)
        n = self.nlev
        for k in range(n):
            fr.ax.add_patch(Rectangle((x + k * (w - 20) / n, y + 34), (w - 20) / n, 18, fc=cm(k / (n - 1)), ec=th.muted, lw=0.5, zorder=19))
            fr.text(x + k * (w - 20) / n, y + 76, f"{self.lo + (self.hi - self.lo) * k / n:,.0f}".replace(",", " "), 17)
        fr.text(x + w - 20, y + 76, f"{self.hi:,.0f}".replace(",", " "), 17, ha="right")
        fr.note("Countries without numbers are left blank. Years without a number are filled in along a straight line.", y=y + 118, size=18)
        if self.icon:
            IC.draw(fr.ax, self.icon, x + w - 44, y + 176, 64, colour=th.muted, zorder=19, alpha=0.8)

    def moving(self, fr, mv, t):
        th = self.theme
        pos = t * (len(self.yrs) - 1)
        i = min(int(pos), len(self.yrs) - 2)
        u = pos - i
        cur = self.d["values"][:, i] * (1 - u) + self.d["values"][:, i + 1] * u
        self.cur, self.pos = cur, pos
        cm = th.cmap("seq")
        q = np.clip((cur - self.lo) / (self.hi - self.lo), 0, 0.999)
        q = np.floor(q * self.nlev) / (self.nlev - 1)
        edge = T.mix(th.bg, th.bg2, 0.5)
        for g, c in zip(self.d["geoms"], q):
            mv.patch([g], fc=cm(c), ec=edge, lw=0.9, zorder=3.9)
        mv.coast(self.res, width=0.9)
        fr.big(f"{self.yrs[0] + pos:.0f}", f"middle country: {np.median(cur):,.0f} {self.d['unit']}".replace(",", " "))

    def chart_draw(self, ax, t):
        th, d = self.theme, self.d
        names = [d["names"][i] for i in self.pick]
        v = d["values"][self.pick]
        fmt = "{:.0f}" if self.hi > 20 else "{:.1f}"
        short = d["label"] if len(d["label"]) < 34 else d["label"].split("(")[0].strip()
        if self.chart == "dumbbell":
            CH.dumbbell(ax, v[:, 0], self.cur[self.pick], names, th, t=1, a_label=str(self.yrs[0]), b_label="now", fmt=fmt,
                        title=f"{short}: then and now", size=19, xticks=list(np.linspace(self.lo, self.hi, 5)), xfmt="{:.0f}")
        elif self.chart == "slope":
            CH.slope(ax, v[:, 0], v[:, -1], names, th, t=t, left_label=str(self.yrs[0]), right_label=str(self.yrs[-1]), fmt=fmt, title=short, size=18)
        elif self.chart == "bump":
            step = max(1, (len(self.yrs) - 1) // 5)
            idx = np.unique(np.r_[np.arange(0, len(self.yrs), step), len(self.yrs) - 1])
            ranks = np.argsort(-d["values"][:, idx], axis=0).argsort(axis=0) + 1
            sub = ranks[self.pick]
            sub = sub.argsort(axis=0).argsort(axis=0) + 1
            CH.bump(ax, self.yrs[idx], sub, names, th, t=t, title=f"{short}: rank among these countries", size=18,
                    xticks=list(self.yrs[idx][::2]), xfmt="{:.0f}", highlight=range(min(6, len(names))))
        else:
            CH.sparklines(ax, self.yrs, v[:7], names[:7], th, t=t, fmt=fmt, title=short, size=19, shared=True)


# ------------------------------------------------------------------------------------------------------------- vortex
class Vortex(Scene):
    """The polar vortex at 10 hPa through one winter, seen from above the pole."""

    explorer = "vortex"
    says = "The stratospheric polar vortex through one winter (ERA5, 10 hPa)."
    charts = ("horizon", "timeline", "gauge")
    default_chart = "horizon"
    icons = ("snowflake", "wind")
    default_icon = None
    seconds = 15.0
    proj = "polar"
    land = False
    PARAMS = {"winter": dict(default=2020, choices=tuple(S.WINTERS), help="the year the winter starts (2020 = winter 2020/21)")}

    def load(self, winter):
        d = S.vortex(int(winter))
        self.d = d
        self.box = (-180, 180, 20.0, 90.0)
        self.lon0 = 0.0
        self.title = f"The polar vortex, winter {d['label']}"
        self.kicker = "stratosphere, 10 hPa (about 30 km up)"
        rev = np.nonzero(d["u60"] < 0)[0]
        self.rev = rev
        txt = (f"On {_dmy(d['day'][rev[0]])} the wind around 60°N turned from westerly to easterly: a sudden stratospheric warming."
               if len(rev) else "The west-to-east wind around 60°N stayed westerly all winter: the vortex held.")
        self.subtitle = f"Temperature and height of the 10 hPa level, every day from 1 November to 31 March. {txt}"
        self.credit_lines = [d["credit"]]
        self.tlim = (-85.0, -15.0)
        self.others = {}
        for w in S.WINTERS:
            try:
                self.others[w] = S.vortex(w)
            except FileNotFoundError:
                continue

    def view(self, fr):
        x, y, w, h = fr.rect("map")
        return MK.MapView(fr, self.box, "polar", rect=(x, y, w, h), lon0=0.0)

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        th = self.theme
        fr.colourbar(x, y + 40, w - 20, th.cmap("temp"), *self.tlim, [-80, -60, -40, -20], "temperature at 10 hPa (°C)")
        fr.key(x, y + 132, [("line", th.accent, "edge of the vortex (10 hPa height 30.2 km)"), ("line", th.ink, "height of the 10 hPa level, every 0.4 km")],
               size=19, gap=28)
        if self.icon:
            IC.draw(fr.ax, self.icon, x + w - 44, y + 196, 56, colour=th.muted, zorder=19)

    def moving(self, fr, mv, t):
        th, d = self.theme, self.d
        n = len(d["day"])
        pos = t * (n - 1)
        i = min(int(pos), n - 2)
        u = pos - i
        tt = d["t"][i] * (1 - u) + d["t"][i + 1] * u
        zz = d["z"][i] * (1 - u) + d["z"][i + 1] * u
        mv.raster(tt, d["lon"], d["lat"], th.cmap("temp"), *self.tlim, zorder=2.0, step=2, alpha=0.92, levels=14)
        mv.coast("110m", width=0.9)
        mv.graticule(labels=True, zorder=4.0)
        lon = np.r_[d["lon"], d["lon"][0] + 360]
        Z = np.c_[zz, zz[:, :1]]
        LON, LAT = np.meshgrid(lon, d["lat"])
        keep = d["lat"] >= 20
        X, Y = mv.xy(LON[keep], LAT[keep])
        cs = fr.ax.contour(X, Y, Z[keep], levels=np.arange(28.6, 32.4, 0.4), colors=[th.ink], linewidths=0.8, alpha=0.55, zorder=5)
        ce = fr.ax.contour(X, Y, Z[keep], levels=[30.2], colors=[th.accent], linewidths=3.0, zorder=6)
        mv.clip([cs, ce])
        fr.ax.set_xlim(0, fr.W)
        fr.ax.set_ylim(fr.H, 0)
        self.i, self.u60 = i, float(d["u60"][i] * (1 - u) + d["u60"][i + 1] * u)
        o = d["day"][i].astype(object)
        way = "westerly" if self.u60 >= 0 else "EASTERLY"
        fr.big(f"{o.day} {ABBR[o.month - 1]}", f"{o.year}  ·  wind at 60°N: {abs(self.u60):.0f} m/s {way}")

    def chart_draw(self, ax, t):
        th, d = self.theme, self.d
        n = len(d["day"])
        x = np.arange(n)
        ticks = {int(j): f"1 {ABBR[dd.astype(object).month - 1]}" for j, dd in enumerate(d["day"]) if dd.astype(object).day == 1}
        if self.chart == "horizon":
            ws = sorted(self.others)
            rows = [np.interp(x, np.arange(len(self.others[w]["u60"])), self.others[w]["u60"]) for w in ws]
            lo_hue, hi_hue = {"blue_orange": ("blue", "orange"), "teal_brown": ("teal", "brown"),
                              "purple_green": ("purple", "green")}[th.diverging]
            CH.horizon(ax, x, rows, [S.WINTERS[w] for w in ws], th, t=t, bands=3, vmax=60,
                       title=f"Wind around 60°N: westerly ({hi_hue}), easterly ({lo_hue})", size=19, xticks=ticks,
                       highlight=ws.index(int(self.params["winter"])))
        elif self.chart == "timeline":
            CH.timeline(ax, x, d["u60"], th, t=t, title="West-to-east wind around 60°N (m/s)", size=19, xticks=ticks, yticks=[-20, 0, 20, 40, 60],
                        yfmt="{:.0f}", fill=False, bands=[(0, "0: reversal")], unit="m/s")
        else:
            CH.gauge(ax, self.u60, -30, 70, th, label="west-to-east wind at 60°N", unit="m/s", bands=[(0, "0")], size=22)


# ------------------------------------------------------------------------------------------------------------- quakes
class Quakes(Scene):
    """Large earthquakes since 1960: each appears on its day with a ring that spreads and fades."""

    explorer = "quakes"
    says = "Earthquakes of magnitude 6 and above since 1960 (USGS ComCat)."
    charts = ("beeswarm", "waffle", "timeline", "calendar")
    default_chart = "beeswarm"
    icons = ("earthquake",)
    default_icon = "earthquake"
    seconds = 18.0
    PARAMS = {"region": dict(default="world", choices=tuple(S.QUAKE_REGIONS), help="the region"),
              "years": dict(default="1960-2025", help='"1960-2025"'),
              "min_mag": dict(default=6.0, help="lowest magnitude (5.5 to 8)")}

    def load(self, region, years, min_mag):
        d = S.quakes(region, years, float(min_mag))
        self.d = d
        self.box = d["box"]
        self.res = "110m" if self.box[1] - self.box[0] > 70 else "50m"
        self.y0, self.y1 = d["years"]
        t0, t1 = np.datetime64(f"{self.y0}-01-01"), np.datetime64(f"{self.y1 + 1}-01-01")
        self.t0, self.t1 = t0, t1
        self.frac = (d["time"] - t0) / (t1 - t0)
        self.year = np.array([_year_of(q) for q in d["time"]])
        self.klass = np.searchsorted([7.0, 8.0], d["mag"], side="right")
        self.size = 5 + 5.5 * (d["mag"] - float(min_mag)) ** 2.0 * 6
        big = np.argsort(-d["mag"])[:5]
        self.big = [int(b) for b in big if d["mag"][b] >= 8.5]
        self.title = f"Where the Earth quakes: {d['where']}"
        self.kicker = "earthquakes"
        count = f"{len(d['mag']):,}".replace(",", " ")
        self.subtitle = (f"{count} earthquakes of magnitude {float(min_mag):g} and above, {self.y0} to {self.y1}. Each one "
                         f"appears on its day; a bigger dot is a bigger earthquake.")
        self.credit_lines = [d["credit"]]

    def colours(self):
        th = self.theme
        seq = th.stops("seq")
        return [seq[len(seq) // 2], seq[-1] if th.mood == "dark" else seq[-2], th.accent]

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        c = self.colours()
        yy = fr.key(x, y + 26, [("dot", c[0], "magnitude below 7"), ("dot", c[1], "magnitude 7 to 7.9"), ("dot", c[2], "magnitude 8 and more")], size=20, gap=29)
        if self.icon:
            IC.draw(fr.ax, self.icon, x + w - 60, y + 50, 84, colour=self.theme.muted, zorder=19)
        fr.note("Most large earthquakes lie along the edges of the plates, above all around the Pacific.", y=yy + 10, size=19)

    def moving(self, fr, mv, t):
        th, d = self.theme, self.d
        x, y = self.px(mv, "q", d["lon"], d["lat"], wrap=False)
        seen = self.frac <= t if t < 1 else np.ones(len(x), bool)
        self.seen = seen
        cols = np.array(self.colours(), dtype=object)[self.klass]
        o = np.argsort(d["mag"][seen])
        if th.glow:
            mv.clip(fr.ax.scatter(x[seen][o], y[seen][o], s=self.size[seen][o] * 5, c=list(cols[seen][o]), alpha=0.10, linewidths=0, zorder=6))
        mv.clip(fr.ax.scatter(x[seen][o], y[seen][o], s=self.size[seen][o], c=list(cols[seen][o]), alpha=0.85, linewidths=0.3,
                              edgecolors=T.mix(th.bg, th.bg2, 0.5), zorder=7))
        pulse = 0.9 / self.seconds
        new = seen & (self.frac > t - pulse) & (d["mag"] >= 6.5) & (t < 1)
        for j in np.nonzero(new)[0]:
            a = (t - self.frac[j]) / pulse
            mv.clip(fr.ax.scatter([x[j]], [y[j]], s=self.size[j] * (2 + 22 * a), facecolor="none", edgecolor=cols[j], linewidths=1.8, alpha=1 - a, zorder=8))
        for b in self.big:
            if seen[b]:
                yr = self.year[b]
                side = -1 if x[b] > mv.x + mv.w * 0.8 else 1
                fr.text(x[b] + side * 16, y[b] - 12, f"M {d['mag'][b]:.1f}  {yr}", 19, role="bold", ha="left" if side > 0 else "right",
                        halo=T.mix(th.bg, th.bg2, 0.5), zorder=15)
        now = self.y0 + t * (self.y1 + 1 - self.y0)
        self.now_year = min(int(now), self.y1)
        fr.big(str(self.now_year), f"{int(seen.sum()):,} earthquakes so far".replace(",", " "))

    def chart_draw(self, ax, t):
        th, d, seen = self.theme, self.d, self.seen
        if self.chart == "beeswarm":
            m = d["mag"] >= 7.0
            dec0 = self.y0 // 10 * 10
            g = (self.year - dec0) // 10
            ng = int(g.max()) + 1
            order = np.full(len(m), 10 ** 9)
            order[m] = np.arange(m.sum())
            shown = (seen & m).sum() / max(m.sum(), 1)
            CH.beeswarm(ax, d["mag"][m], g[m], [f"{dec0 + 10 * k}s" for k in range(ng)], th, t=shown if t < 1 else 1, dot=11, spread=0.03,
                        yticks=[7, 7.5, 8, 8.5, 9, 9.5], yfmt="{:.1f}", title="Every earthquake of magnitude 7 and above, by decade", size=18)
        elif self.chart == "waffle":
            unit = max(1, int(np.ceil(len(d["mag"]) / 130)))
            CH.waffle(ax, np.bincount(self.klass[seen], minlength=3), ["below 7", "7 to 7.9", "8 and more"], th, cols=13, unit=unit,
                      colours=self.colours(), title=f"Earthquakes so far (one square = {unit})", size=20)
        elif self.chart == "calendar":
            yrs = np.arange(self.y0, self.y1 + 1)
            mon = d["time"].astype("datetime64[M]").astype(int) % 12
            v = np.zeros((len(yrs), 12))
            np.add.at(v, (self.year[seen] - self.y0, mon[seen]), 1)
            full = np.zeros_like(v)
            np.add.at(full, (self.year - self.y0, mon), 1)
            v[yrs > self.now_year] = np.nan
            CH.calendar(ax, v, [str(q) for q in yrs], theme=th, title="Earthquakes in each month", size=18, vmin=0, vmax=np.percentile(full, 99),
                        row_step=10, gap=0.0)
        else:
            yrs = np.arange(self.y0, self.y1 + 1)
            c = np.bincount(self.year - self.y0, minlength=len(yrs)).astype(float)
            CH.timeline(ax, yrs, c, th, t=t, title="Earthquakes in each year", size=20, xticks=[q for q in yrs if q % 20 == 0], xfmt="{:.0f}",
                        yticks=list(np.round(np.linspace(0, c.max(), 4), -1)))


# ---------------------------------------------------------------------------------------------------------------- air
class Air(Scene):
    """Where the monsoon air over Dhaka comes from: five-day back trajectories, each drawn towards the city."""

    explorer = "air"
    says = "Five-day paths of the air that arrives over Dhaka in the monsoon (from ERA5 winds)."
    charts = ("rose", "ridgeline", "timeline")
    default_chart = "rose"
    icons = ("wind", "raindrop")
    default_icon = "wind"
    seconds = 16.0
    res = "50m"
    PARAMS = {"years": dict(default="2018-2022", help='"2018-2022"'),
              "every": dict(default=4, help="keep every n-th trajectory (4 = one a day)")}

    def load(self, years, every):
        d = S.air()
        yr = d["when"].astype("datetime64[Y]").astype(int) + 1970
        y0, y1 = S.parse_years(years, int(yr.min()), int(yr.max()))
        keep = np.nonzero((yr >= y0) & (yr <= y1))[0][:: max(1, int(every))]
        if len(keep) < 10:
            raise ValueError("too few trajectories for these years")
        self.lon, self.lat, self.when = d["lon"][keep], d["lat"][keep], d["when"][keep]
        self.at = d["at"]
        self.box = S.auto_box(np.percentile(self.lon, [1, 99]), np.percentile(self.lat, [1, 99]), 0.04, 30)
        k = 48                                               # 48 hours before arrival (hourly points)
        dx = (self.lon[:, -1 - k] - self.at[0]) * np.cos(np.radians(self.at[1])) * 111.2
        dy = (self.lat[:, -1 - k] - self.at[1]) * 111.2
        self.bearing = np.degrees(np.arctan2(dx, dy)) % 360
        self.dist = np.hypot(dx, dy)
        self.month = self.when.astype("datetime64[M]").astype(int) % 12 + 1
        self.title = "Where Dhaka's monsoon air comes from"
        self.kicker = "air on the move"
        self.subtitle = (f"{len(keep)} paths of the air that arrived 800 m above Dhaka, June to September {y0}-{y1}: the five days before "
                         f"each arrival. Every path draws from its start to the city.")
        self.credit_lines = [d["credit"]]
        n = len(keep)
        self.overlap = 1 - min(1.0, (self.seconds / 1.1 - 1) / max(n - 1, 1))

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        th = self.theme
        yy = fr.key(x, y + 26, [("line", th.track, "the path of one air parcel over five days"), ("dot", th.accent, "Dhaka, where the paths end")], size=20)
        fr.note("The rose counts where each parcel was two days before it arrived: the direction the air came FROM.", y=yy + 10, size=19)
        if self.icon:
            IC.draw(fr.ax, self.icon, x + w - 50, y + h - 30, 70, colour=th.muted, zorder=19)

    def moving(self, fr, mv, t):
        th = self.theme
        n = len(self.lon)
        paths = [self.px(mv, i, self.lon[i], self.lat[i]) for i in range(n)]
        f = TD.stagger(n, t, self.overlap)
        TD.draw_many(fr.ax, paths, f, th, width=0.9, settled_alpha=0.20 if n > 300 else 0.35, clip=mv.clip_patch, head_size=0.55, glow=False)
        x, y = mv.xy(*self.at)
        fr.ax.scatter([x], [y], s=150, color=th.accent, edgecolor=T.mix(th.bg, th.bg2, 0.5), linewidths=2, zorder=13)
        fr.text(x + 16, y - 14, "Dhaka", 24, role="bold", halo=T.mix(th.bg, th.bg2, 0.5), zorder=15)
        self.seen = f >= 1
        act = np.nonzero(f > 0)[0]
        o = self.when[int(act[-1]) if len(act) else 0].astype("datetime64[D]").astype(object)
        fr.big(f"{ABBR[o.month - 1]} {o.year}", f"{int(self.seen.sum())} of {n} paths have arrived")

    def chart_draw(self, ax, t):
        th, seen = self.theme, self.seen
        if t >= 1:
            seen = np.ones_like(seen)
        if self.chart == "rose":
            b = self.bearing[seen] if seen.sum() > 3 else self.bearing[:4]
            CH.rose(ax, b, theme=th, bins=16, title="Where the air was two days before", size=20)
        elif self.chart == "ridgeline":
            edges = np.linspace(0, np.percentile(self.dist, 99), 31)
            mid = (edges[:-1] + edges[1:]) / 2
            hist = lambda sel: np.convolve(np.histogram(self.dist[sel], edges)[0], [0.25, 0.5, 0.25], "same").astype(float)  # noqa: E731
            rows = np.array([hist(seen & (self.month == m)) for m in (6, 7, 8, 9)])
            full = max(1.0, max(hist(self.month == m).max() for m in (6, 7, 8, 9)))
            CH.ridgeline(ax, mid, rows, ["June", "July", "August", "September"], th, title="How far away the air was two days before (km)",
                         size=19, xticks=list(np.round(np.linspace(0, mid[-1], 4), -2)), xfmt="{:.0f}", vmax=full)
        else:
            o = np.argsort(self.when)
            CH.timeline(ax, np.arange(len(o)), self.dist[o], th, t=t, title="Distance of the air two days before arrival (km)", size=19,
                        yticks=[0, 1000, 2000, 3000], fill=False)


# -------------------------------------------------------------------------------------------------------------- river
class River(Scene):
    """A braided river that moves: the water of each dry season, and how often each place was water."""

    explorer = "river"
    says = "The Jamuna's dry-season water, year by year, from Sentinel-2."
    charts = ("area_stack", "timeline", "sparklines")
    default_chart = "area_stack"
    icons = ("river", "wave")
    default_icon = "river"
    seconds = 12.0
    PARAMS = {"years": dict(default="2019-2026", help='"2019-2026"')}

    def load(self, years):
        d = S.river()
        y0, y1 = S.parse_years(years, int(d["years"][0]), int(d["years"][-1]))
        keep = (d["years"] >= y0) & (d["years"] <= y1)
        if keep.sum() < 2:
            raise ValueError("choose at least two years")
        self.w = d["water"][keep]
        self.yrs = d["years"][keep]
        self.d = d
        km2 = (d["res_m"] / 1000.0) ** 2
        self.area = self.w.reshape(len(self.yrs), -1).sum(1) * km2
        stay = np.r_[self.area[0], [(self.w[i] & self.w[i - 1]).sum() * km2 for i in range(1, len(self.yrs))]]
        self.stay, self.new = stay, self.area - stay
        self.box = (0, 1, 0, 1)
        self.title = "The Jamuna never stays put"
        self.kicker = "a river that moves"
        self.subtitle = (f"Water in the dry seasons of {self.yrs[0]} to {self.yrs[-1]} along 54 km of the river. Left: the water of each "
                         f"year in turn. Right: in how many of the years each place was water.")
        self.credit_lines = [d["credit"]]

    def view(self, fr):
        return None

    def still(self, fr, mv):
        fr.title(self.title, self.subtitle, self.kicker)
        fr.credits(self.credit_lines, self.author)
        self.legend(fr)

    def _panels(self, fr):
        x, y, w, h = fr.rect("map")
        ny, nx = self.w.shape[1:]
        gap = 28
        pw = min((w - gap) / 2, (h - 34) * nx / ny)
        ph = pw * ny / nx
        x0 = x + (w - (2 * pw + gap)) / 2
        return [(x0, y + 34, pw, ph), (x0 + pw + gap, y + 34, pw, ph)]

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        th = self.theme
        n = len(self.yrs)
        cm = th.cmap("seq")
        from matplotlib.patches import Rectangle

        fr.text(x, y + 22, "number of years a place was water", 19, colour=th.muted)
        for k in range(n):
            fr.ax.add_patch(Rectangle((x + k * (w - 20) / n, y + 34), (w - 20) / n, 18, fc=cm(0.12 + 0.88 * k / max(n - 1, 1)), ec=th.muted, lw=0.5, zorder=19))
            fr.text(x + (k + 0.5) * (w - 20) / n, y + 76, str(k + 1), 17, ha="center")
        fr.key(x, y + 116, [("box", th.accent2, "water this year"), ("box", T.mix(th.accent2, th.land, 0.72), "water the year before, now gone")], size=19, gap=28)
        if self.icon and w > 500:
            IC.draw(fr.ax, self.icon, x + w - 44, y + 150, 70, colour=th.muted, zorder=19)
        for (px, py, pw, ph), lab in zip(self._panels(fr), ("the water of one year", "all years together")):
            fr.text(px, py - 10, lab, 21, role="bold")
            fr.ax.add_patch(Rectangle((px, py), pw, ph, fc=th.land, ec=th.coast, lw=1.2, zorder=2))
        (px, py, pw, ph) = self._panels(fr)[0]
        kmpx = self.d["res_m"] / 1000 * self.w.shape[2] / pw
        fr.ax.plot([px + 14, px + 14 + 10 / kmpx], [py + ph - 16, py + ph - 16], color=th.ink, lw=3, zorder=12)
        fr.text(px + 14, py + ph - 24, "10 km", 17, zorder=12)

    def moving(self, fr, mv, t):
        th = self.theme
        n = len(self.yrs)
        pos = t * (n - 1)
        i = int(round(pos)) if t >= 1 else min(int(pos + 1e-9), n - 1)
        u = pos - int(pos)
        a, b = self._panels(fr)
        land, cur, old = T.rgb(th.land), T.rgb(th.accent2), T.rgb(T.mix(th.accent2, th.land, 0.72))
        img = np.zeros((*self.w.shape[1:], 4), np.float32)
        if i > 0:
            img[self.w[i - 1]] = [*old, 1.0]
        fade = min(1.0, u * 2.5) if (0 < i == int(pos) and t < 1) else 1.0
        img[self.w[i]] = [*(old * (1 - fade) + cur * fade), 1.0] if i > 0 else [*cur, 1.0]
        both = self.w[i] & (self.w[i - 1] if i > 0 else self.w[i])
        img[both] = [*cur, 1.0]
        fr.ax.imshow(img, extent=(a[0], a[0] + a[2], a[1] + a[3], a[1]), interpolation="bilinear", aspect="auto", zorder=3)
        count = self.w[: i + 1].sum(0)
        cm = th.cmap("seq")
        rgba = cm(0.12 + 0.88 * (count - 1) / max(n - 1, 1))
        rgba[..., 3] = count > 0
        fr.ax.imshow(rgba, extent=(b[0], b[0] + b[2], b[1] + b[3], b[1]), interpolation="bilinear", aspect="auto", zorder=3)
        fr.ax.set_xlim(0, fr.W)
        fr.ax.set_ylim(fr.H, 0)
        self.i = i
        fr.big(str(self.yrs[i]), f"{self.area[i]:.0f} km² of water; {self.new[i]:.0f} km² where there was none the year before" if i else
               f"{self.area[i]:.0f} km² of water")

    def chart_draw(self, ax, t):
        th = self.theme
        tt = self.i / max(len(self.yrs) - 1, 1) if t < 1 else 1
        if self.chart == "area_stack":
            CH.area_stack(ax, self.yrs, [self.stay, self.new], ["water also the year before", "new water"], th, t=max(tt, 0.02),
                          title="Area of water each dry season (km²)", size=19, xticks=list(self.yrs[::2]), xfmt="{:.0f}",
                          yticks=list(np.round(np.linspace(0, self.area.max(), 4), -1)))
        elif self.chart == "timeline":
            CH.timeline(ax, self.yrs, self.area, th, t=max(tt, 0.02), title="Area of water each dry season (km²)", size=19, xticks=list(self.yrs[::2]),
                        xfmt="{:.0f}", yticks=list(np.round(np.linspace(0, self.area.max(), 4), -1)), unit="km²")
        else:
            CH.sparklines(ax, self.yrs, [self.area, self.stay, self.new], ["all water", "kept", "new"], th, t=max(tt, 0.02), fmt="{:.0f} km²",
                          title="Water each dry season", size=20)


# ----------------------------------------------------------------------------------------------------------- pressure
class Pressure(Scene):
    """A storm on a weather chart: isobars every 4 hPa, wind speed underneath, and the path of the low drawing on."""

    explorer = "pressure"
    says = "Storm Ciarán hour by hour: isobars, wind and the path of the low (ERA5)."
    charts = ("timeline", "gauge")
    default_chart = "timeline"
    icons = ("wind", "cyclone_nh")
    default_icon = "cyclone_nh"
    seconds = 14.0
    res = "50m"
    PARAMS = {"hours": dict(default="0-47", help='first and last hour of 1-2 November 2023, "0-47"')}

    def load(self, hours):
        d = S.ciaran()
        a, b = S.parse_years(hours, 0, len(d["time"]) - 1)
        if b - a < 3:
            raise ValueError("choose at least four hours")
        sl = slice(a, b + 1)
        self.d = d
        self.msl, self.spd, self.time = d["msl"][sl], d["speed"][sl], d["time"][sl]
        from scipy.ndimage import gaussian_filter

        sm = np.array([gaussian_filter(m, 2.0) for m in self.msl])
        k0 = int(sm.reshape(len(sm), -1).min(1).argmin())            # the hour of the deepest low: start there,
        iy0, ix0 = np.unravel_index(int(sm[k0].argmin()), sm.shape[1:])
        iy, ix = np.zeros(len(sm), int), np.zeros(len(sm), int)
        iy[k0], ix[k0] = iy0, ix0
        reach = 10                                                    # then follow the same low hour by hour (2.5 degrees)
        for order in (range(k0 + 1, len(sm)), range(k0 - 1, -1, -1)):
            py, px_ = iy0, ix0
            for k in order:
                a0, a1 = max(0, py - reach), min(sm.shape[1], py + reach + 1)
                b0, b1 = max(0, px_ - reach), min(sm.shape[2], px_ + reach + 1)
                j = int(sm[k, a0:a1, b0:b1].argmin())
                py, px_ = a0 + j // (b1 - b0), b0 + j % (b1 - b0)
                iy[k], ix[k] = py, px_
        self.low_lon, self.low_lat = d["lon"][ix], d["lat"][iy]
        self.low_p = self.msl[np.arange(len(sm)), iy, ix]
        inside = np.nonzero((ix > 18) & (iy > 4) & (iy < sm.shape[1] - 5))[0]     # hours when the centre is inside the data
        self.k_in = int(inside[0]) if len(inside) else 0
        self.low_p = self.low_p.astype(float)
        self.low_p[: self.k_in] = np.nan                               # before that the centre is west of the data
        self.vmax = self.spd.reshape(len(sm), -1).max(1) * 3.6
        self.sm = sm
        lay = MK.LAYOUTS[self.orientation]["map"]                      # a box the data fills: as wide as the data, as tall as fits
        w0, e0 = float(d["lon"][0]) + 0.5, float(d["lon"][-1]) - 0.5
        tall = min((e0 - w0) * np.cos(np.radians(50.5)) * lay[3] / lay[2], float(d["lat"][-1] - d["lat"][0]) - 1.0)
        self.box = (w0, e0, 50.5 - tall / 2, 50.5 + tall / 2)
        self.title = "Storm Ciarán crosses north-west Europe"
        self.kicker = "a storm on the weather chart"
        k = int(np.nanargmin(self.low_p))
        self.subtitle = (f"Sea-level pressure (lines every 4 hPa) and 10-m wind, every hour of 1-2 November 2023. Lowest pressure of the "
                         f"storm {self.low_p[k]:.0f} hPa at {str(self.time[k])[11:13]} UTC on {_dmy(self.time[k])}. The path of the low draws as it moves.")
        self.credit_lines = [d["credit"]]

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        th = self.theme
        fr.colourbar(x, y + 40, w - 20, th.cmap("seq"), 0, 120, [0, 40, 80, 120], "10-m wind speed (km/h)")
        ent = [("line", th.coast, "isobars, every 4 hPa"), ("line", th.accent, "path of the centre of the low")]
        if self.icon:
            ent.append((self.icon, th.accent, "the low now" + ("; it turns anticlockwise" if self.icon == "cyclone_nh" else "")))
        fr.key(x, y + 130, ent, size=19, gap=28, icon_size=30)

    def moving(self, fr, mv, t):
        th, d = self.theme, self.d
        n = len(self.time)
        pos = t * (n - 1)
        i = min(int(pos), n - 2)
        u = pos - i
        sp = (self.spd[i] * (1 - u) + self.spd[i + 1] * u) * 3.6
        ms = self.sm[i] * (1 - u) + self.sm[i + 1] * u
        mv.raster(sp, d["lon"], d["lat"], th.cmap("seq"), 0, 120, alpha=0.80, zorder=2.1, levels=12)
        mv.coast(self.res, borders=True, width=1.1)
        LON, LAT = np.meshgrid(d["lon"], d["lat"])
        X, Y = mv.xy(LON, LAT)
        cs = fr.ax.contour(X, Y, ms, levels=np.arange(940, 1041, 4), colors=[th.coast], linewidths=1.2, alpha=0.9, zorder=5)
        cb = fr.ax.contour(X, Y, ms, levels=np.arange(940, 1041, 20), colors=[th.coast], linewidths=2.4, zorder=5.1)
        mv.clip([cs, cb])
        fr.ax.set_xlim(0, fr.W)
        fr.ax.set_ylim(fr.H, 0)
        k_in = self.k_in
        x, y = self.px(mv, "low", self.low_lon[k_in:], self.low_lat[k_in:])
        s = TD.lengths(x, y)
        p = self.low_p[i + 1] if not np.isfinite(self.low_p[i]) else self.low_p[i] * (1 - u) + self.low_p[i + 1] * u
        if pos >= k_in and s[-1] > 0:                                  # the centre is on the map: draw its path up to now
            f = float(np.interp(pos - k_in, np.arange(len(s)), s) / s[-1]) if t < 1 else 1.0
            TD.draw_track(fr.ax, x, y, max(f, 1e-4), th, colour=th.accent, width=3.6, clip=mv.clip_patch, zorder=9, start_dot=True)
            hx, hy = TD.partial(x, y, f)[2]
            if self.icon:
                IC.draw(fr.ax, self.icon, hx, hy, 64, colour=th.accent, angle=360 * 0.6 * self.seconds * t if self.icon == "cyclone_nh" else 0,
                        edge=T.mix(th.bg, th.bg2, 0.5), edge_width=1.4, zorder=12, clip=mv.clip_patch)
            fr.text(hx + 40, hy - 26, f"L {p:.0f}", 30, role="num", colour=th.ink, halo=T.mix(th.bg, th.bg2, 0.5), zorder=15)
        self.pos = pos
        now = self.time[i] + np.timedelta64(int(u * 60), "m")
        o = now.astype("datetime64[m]").astype(object)
        self.now_v = float(self.vmax[i] * (1 - u) + self.vmax[i + 1] * u)
        fr.big(f"{o.day} {ABBR[o.month - 1]}", f"{o.year}, {o.hour:02d} UTC  ·  " + (f"pressure at the centre {p:.0f} hPa" if np.isfinite(p)
                                                                               else "the low is still west of the map"))

    def chart_draw(self, ax, t):
        th = self.theme
        n = len(self.time)
        if self.chart == "timeline":
            base = 940.0
            ticks = {float(j): f"{str(self.time[j])[8:10]} Nov {str(self.time[j])[11:13]}h" for j in range(0, n, 12)}
            CH.timeline(ax, np.arange(n), self.low_p - base, th, t=self.pos / (n - 1), title="Pressure at the centre of the low (hPa above 940)", size=19,
                        xticks=ticks, yticks=[0, 20, 40, 60], fill=True)
        else:
            CH.gauge(ax, self.now_v, 0, 160, th, label="strongest 10-m wind on the map", unit="km/h", bands=[(62, "gale"), (89, "storm"), (118, "hurricane force")],
                     size=21)


# ------------------------------------------------------------------------------------------------------------ sea ice
class SeaIce(Scene):
    """Arctic sea ice in one month of each year, with the first year's ice edge kept as a line."""

    explorer = "sea_ice"
    says = "Arctic sea ice in one month, year after year (NSIDC Sea Ice Index)."
    charts = ("calendar", "timeline")
    default_chart = "calendar"
    icons = ("snowflake",)
    default_icon = "snowflake"
    seconds = 16.0
    proj = "polar"
    PARAMS = {"month": dict(default=9, help="the month, 1 to 12 (9 = September, the yearly minimum)"),
              "years": dict(default="1979-2025", help='"1979-2025"')}

    def load(self, month, years):
        d = S.sea_ice(int(month), years, log=self.log)
        self.d = d
        self.box = (-180, 180, 55.0, 90.0)
        self.lon0 = 0.0
        self.yrs = d["years"]
        self.ext = d["extent"][:, int(month) - 1]
        mname = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][int(month) - 1]
        self.mname = mname
        k = int(np.nanargmin(self.ext))
        self.title = f"Arctic sea ice, every {mname}"
        self.kicker = "sea ice"
        self.subtitle = (f"Ice cover in {mname} from {self.yrs[0]} to {self.yrs[-1]}. The line is the ice edge of {self.yrs[0]}. "
                         f"Smallest {mname} extent: {self.ext[k]:.2f} million km² in {self.yrs[k]}.")
        self.credit_lines = [d["credit"]]
        from scipy.ndimage import gaussian_filter

        self.first = gaussian_filter(np.nan_to_num(d["conc"][0], nan=0.0), 1.5)

    def view(self, fr):
        return MK.MapView(fr, self.box, "polar", lon0=0.0)

    def _ice_cmap(self):
        from matplotlib.colors import LinearSegmentedColormap

        th = self.theme
        ground = th.sea or T.mix(th.bg, th.bg2, 0.5)
        ice = "#ffffff" if th.mood == "dark" else T.mix(th.accent2, "#ffffff", 0.0)
        return LinearSegmentedColormap.from_list("ice", [ground, T.mix(ground, ice, 0.55), ice])

    def legend(self, fr):
        x, y, w, h = fr.rect("legend")
        th = self.theme
        fr.colourbar(x, y + 40, w - 20, self._ice_cmap(), 0, 100, [0, 15, 50, 100], "share of the sea covered by ice (%)")
        fr.key(x, y + 132, [("line", th.accent, f"ice edge (15 %) in {self.mname} {self.yrs[0]}")], size=19)
        if self.icon:
            IC.draw(fr.ax, self.icon, x + w - 44, y + 180, 60, colour=th.muted, zorder=19)

    def moving(self, fr, mv, t):
        th, d = self.theme, self.d
        n = len(self.yrs)
        pos = t * (n - 1)
        i = min(int(pos), n - 2)
        u = min(1.0, (pos - i) * 1.6)
        c = np.nan_to_num(d["conc"][i], nan=0.0) * (1 - u) + np.nan_to_num(d["conc"][i + 1], nan=0.0) * u
        mv.raster(np.where(c >= 0.15, c, 0.0), d["lon"], d["lat"], self._ice_cmap(), 0, 1, zorder=2.0, step=2,
                  mask=np.isfinite(d["conc"][i]) & (c >= 0.15))
        mv.coast("110m", width=0.8)
        LON, LAT = np.meshgrid(np.r_[d["lon"], d["lon"][0] + 360], d["lat"])
        X, Y = mv.xy(LON, LAT)
        ce = fr.ax.contour(X, Y, np.c_[self.first, self.first[:, :1]], levels=[0.15], colors=[th.accent], linewidths=2.4, zorder=6)
        mv.clip(ce)
        fr.ax.set_xlim(0, fr.W)
        fr.ax.set_ylim(fr.H, 0)
        self.i = i + (1 if pos - i > 0.5 or t >= 1 else 0)
        self.i = min(self.i, n - 1)
        fr.big(str(self.yrs[self.i]), f"{self.mname} ice extent: {self.ext[self.i]:.2f} million km²")

    def chart_draw(self, ax, t):
        th, d = self.theme, self.d
        if self.chart == "calendar":
            v = d["extent"].copy()
            v[self.i + 1:] = np.nan
            cm, lo, hi = CH.calendar(ax, v, [str(y) for y in self.yrs], theme=th, title="Ice extent of every month (million km²): light = little ice",
                                     size=18, row_step=5, gap=0.0, vmin=float(np.nanmin(d["extent"])), vmax=float(np.nanmax(d["extent"])))
        else:
            CH.timeline(ax, self.yrs, self.ext, th, t=self.i / (len(self.yrs) - 1), title=f"{self.mname} ice extent (million km²)", size=19,
                        xticks=[y for y in self.yrs if y % 10 == 0], xfmt="{:.0f}", yticks=[0, 2, 4, 6, 8], unit="M km²")


SCENES = {c.explorer: c for c in (Animals, Cyclones, Storm, Population, Economy, Vortex, Quakes, Air, River, Pressure, SeaIce)}


def scene(explorer: str, **kw) -> Scene:
    """Build a scene by the name of its explorer (``SCENES``)."""
    key = str(explorer).strip().lower().replace("-", "_")
    if key not in SCENES:
        raise ValueError(f"no explorer named {explorer!r}; the Map Studio explorers are {', '.join(SCENES)}")
    return SCENES[key](**kw)
