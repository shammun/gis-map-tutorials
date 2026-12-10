"""gismaps.avalanche.project: one mountain, one span of days, everything the pictures need.

``Spec``     the choices: place, point of interest, dates, box, look
``Project``  the inputs read for a ``Spec`` (heights, satellite pair, weather, names, borders) and what is worked out
             from them (slope band, hourly snow and rain at the point, the textures laid on the 3-D terrain)
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone

import numpy as np
from scipy import ndimage as ndi

from ..look import themes as T
from . import sources as S
from . import terrain as TR
from .render3d import Terrain

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def nice_day(day: str, year: bool = True) -> str:
    d = datetime.fromisoformat(str(day)[:10])
    return f"{d.day} {MONTHS[d.month - 1]}" + (f" {d.year}" if year else "")


@dataclass
class Spec:
    """The choices of one film.

    name         the mountain's name as printed ("Himlung Himal")
    lat, lon     its summit (or the middle of the place)
    country      printed after the name; found from the summit when left empty
    point        (lat, lon) of a place of interest below the mountain (a camp, a village), or None
    point_label  its label on the map
    event_day    the day of the event, "YYYY-MM-DD"
    days_before, days_after   the days of weather shown before and after it
    box_km       (east-west, north-south) size of the 3-D terrain box in kilometres
    theme        a look of ``gismaps.look.themes``
    vertical     vertical exaggeration of the mountain view (1 = true scale)
    tz_hours, tz_name   local time = UTC + tz_hours, printed with ``tz_name``
    facts        the facts card of a preset: {"lines": [...], "sources": [...], "remembrance": "..."} or None
    s2_ids       (scene before, scene after): Sentinel-2 scene names to use instead of searching (same film every run)
    s2_dates     (day before, day after): take the Sentinel-2 scenes nearest to these days instead of searching
    background   the kind of ground behind the terrain ("" = the theme's own; one of ``themes.BACKGROUNDS``)
    palette      the colours of the rain and snow layers ("" = this film's blues; a key of ``themes.PALETTES``)
    chart        the chart of the storm scene: "bars" (snow and rain per 3 hours), "timeline" (the running total),
                 "area_stack" (snow and rain as stacked areas)
    """

    name: str
    lat: float
    lon: float
    event_day: str
    country: str = ""
    elevation: float | None = None
    point: tuple | None = None
    point_label: str = ""
    days_before: int = 5
    days_after: int = 1
    box_km: tuple = (30.0, 24.0)
    theme: str = "nordic_light"
    vertical: float = 1.0
    region_vertical: float = 10.0
    tz_hours: float = 0.0
    tz_name: str = "UTC"
    key: str = ""
    facts: dict | None = None
    labels: tuple = ()
    path: bool = True
    s2_ids: tuple = ()
    s2_dates: tuple = ()
    background: str = ""
    palette: str = ""
    chart: str = "bars"
    title: str = ""
    subtitle: str = ""

    def __post_init__(self):
        self.key = self.key or f"{slug(self.name)}_{self.event_day[:4]}"
        if self.point is not None:
            self.point = (float(self.point[0]), float(self.point[1]))
        if any(self.s2_dates):
            self.key += "_s2" + "".join(str(d)[5:10].replace("-", "") for d in self.s2_dates)
        self.box_km = (float(self.box_km[0]), float(self.box_km[1]))

    @property
    def centre(self):
        if self.point is None:
            return self.lat, self.lon
        return (self.lat + self.point[0]) / 2, (self.lon + self.point[1]) / 2

    @property
    def box(self):
        return S.box_around(*self.centre, *self.box_km)

    @property
    def region_box(self):
        la, lo = self.centre
        return (max(la - 6.5, -89), min(la + 6.5, 89), lo - 10.5, lo + 10.5)

    @property
    def days(self):
        d = datetime.fromisoformat(self.event_day[:10])
        return (d - timedelta(days=self.days_before)).date().isoformat(), (d + timedelta(days=self.days_after)).date().isoformat()

    def to_json(self) -> dict:
        d = asdict(self)
        d["point"] = list(self.point) if self.point else None
        return d


class Project:
    """Reads every input of a ``Spec`` and works out the layers.

    fast    True = small pictures for a quick run (60-m heights, 40-m satellite pictures); False = full size
    source  "auto" (work folder, then a live read, then the shipped copy of a preset), "live", "shipped"
    """

    def __init__(self, spec: Spec, fast: bool = True, source: str = "auto",
                 layers=("terrain", "precip", "snow", "slope", "satellite", "labels"), log=print):
        self.spec, self.fast, self.log = spec, fast, log
        self.theme = T.get(spec.theme, background=spec.background or None, palette=spec.palette or None)
        layers = list(layers)
        if "storm" in layers:                                    # the old name of the two weather layers together
            layers += ["precip", "snow"]
        self.layers = tuple(dict.fromkeys(layers))
        self.notes: list[str] = []
        key = f"{spec.key}__{'fast' if fast else 'full'}"
        self.key = key
        log(f"reading the inputs of {spec.name} ({'FAST' if fast else 'FULL'}; work folder {S.work(key)})")
        # ---- heights
        d = S.get("dem", key, lambda: S.dem(spec.box, 60.0 if fast else 30.0, log), log, source)
        self.T = Terrain(d["z"], d["lat"], d["lon"], spec.vertical)
        d = S.get("region", key, lambda: S.relief_region(spec.region_box, log), log, source)
        self.R = Terrain(np.maximum(d["z"], -200.0), d["lat"], d["lon"], spec.region_vertical)
        self.globe = S.globe_relief()
        # ---- names and borders
        self.admin = S.get("admin", key, lambda: _admin(spec, log), log, source)
        self.country = spec.country or S.text(self.admin["country"])
        self.district = S.text(self.admin["district"])
        try:
            rows = json.loads(S.text(S.get("osm", key, lambda: {"rows": json.dumps(S.osm_points(spec.box, log))}, log, source)["rows"]))
        except Exception as err:  # noqa: BLE001
            rows = []
            self.notes.append(f"no names from OpenStreetMap ({type(err).__name__})")
        self.osm = rows
        # ---- weather
        self.gfs = None
        if "precip" in self.layers or "snow" in self.layers:
            try:
                self.gfs = S.get("gfs", key, lambda: S.gfs(spec.region_box, *spec.days, log), log, source)
                self.gfs = {k: (v.astype(np.float32) if k in ("precip", "t2m", "zs") else v) for k, v in self.gfs.items()}
            except Exception as err:  # noqa: BLE001
                self.notes.append(f"no weather layer: {str(err)[:160]}")
                log(f"  no weather layer ({type(err).__name__}: {str(err)[:160]})")
        # ---- satellite
        self.s2 = None
        if "satellite" in self.layers:
            try:
                self.s2 = S.get("s2", key, lambda: S.sentinel_pair(spec.box, spec.event_day, 40.0 if fast else 15.0,
                                                                   spec.point or (spec.lat, spec.lon), ids=tuple(spec.s2_ids) or None,
                                                                   dates=tuple(spec.s2_dates) or None, log=log), log, source)
            except Exception as err:  # noqa: BLE001
                self.notes.append(f"no satellite layer: {str(err)[:160]}")
                log(f"  no satellite layer ({type(err).__name__}: {str(err)[:160]})")
        self._derive()

    # ------------------------------------------------------------------------------------------------- worked out
    def _derive(self):
        sp, Tm = self.spec, self.T
        self.slope, self.aspect = TR.slope_aspect(Tm.z, Tm.dx, Tm.dy)
        self.band = TR.steep_band(self.slope)
        self.band_share = float(self.band.mean())
        r, c = Tm.rowcol(sp.lat, sp.lon)                         # the summit: the highest cell within about 400 m of its coordinates
        k = max(1, int(round(400.0 / Tm.dx)))
        near = Tm.z[max(int(r) - k, 0):int(r) + k + 1, max(int(c) - k, 0):int(c) + k + 1]
        self.summit_z = float(sp.elevation or (near.max() if near.size else Tm.z.max()))
        self.point_z = float(Tm.height(*sp.point)[0]) if sp.point else None
        self.line = None
        if sp.point and sp.path and "slope" in self.layers:
            r, c = Tm.rowcol(*sp.point)
            up = 2 if Tm.dx > 45 else 1                          # a coarse grid is made finer first
            F = self.fine(up) if up > 1 else Tm
            self.line = TR.line_to_point(F.z, (float(r) * up, float(c) * up), F.dx, F.dy)
            if self.line is not None:
                self.line["path"] = self.line["path"] / up
            if self.line is None:
                self.notes.append("no steepest-descent line from a 30-45 degree slope passes the point: the line is left out")
        self.series = self._series() if self.gfs is not None else None

    def local(self, hours: int) -> datetime:
        """Hours since 1970 (UTC) -> the local time of the place."""
        return datetime.fromtimestamp(int(hours) * 3600, tz=timezone.utc) + timedelta(hours=self.spec.tz_hours)

    def gfs_on(self, field2d, terrain: Terrain):
        """One weather field (lat, lon) spread smoothly over the points of a height grid."""
        g = self.gfs
        fr = (g["lat"][0] - terrain.lat) / (g["lat"][0] - g["lat"][-1]) * (g["lat"].size - 1)
        fc = (terrain.lon - g["lon"][0]) / (g["lon"][-1] - g["lon"][0]) * (g["lon"].size - 1)
        R, C = np.meshgrid(fr, fc, indexing="ij")
        return ndi.map_coordinates(np.asarray(field2d, dtype=np.float32), [R, C], order=1, mode="nearest")

    def gfs_at(self, name: str, lat: float, lon: float):
        """The hourly values of a weather field at one place (read between the four model points around it)."""
        g = self.gfs
        fr = (g["lat"][0] - lat) / (g["lat"][0] - g["lat"][-1]) * (g["lat"].size - 1)
        fc = (lon - g["lon"][0]) / (g["lon"][-1] - g["lon"][0]) * (g["lon"].size - 1)
        a = g[name]
        if a.ndim == 2:
            return float(ndi.map_coordinates(a, [[fr], [fc]], order=1, mode="nearest")[0])
        return np.array([ndi.map_coordinates(a[i], [[fr], [fc]], order=1, mode="nearest")[0] for i in range(a.shape[0])])

    def _series(self) -> dict:
        """Hourly precipitation at the point (or the summit), split into snow and rain at the height of the ground."""
        sp = self.spec
        la, lo = sp.point or (sp.lat, sp.lon)
        z = self.point_z if sp.point else self.summit_z
        p = self.gfs_at("precip", la, lo)
        t2 = self.gfs_at("t2m", la, lo)
        zs = self.gfs_at("zs", la, lo)
        snow, t = TR.snowfall(p, t2, zs, z)
        return {"time": self.gfs["time"], "precip": p, "snow": snow, "rain": p - snow, "t": t, "zs": zs, "z": z,
                "freezing": zs + t2 / 6.5 * 1000.0, "total": float(p.sum()), "snow_total": float(snow.sum())}

    def snow_step(self, i: int):
        """Snow (mm of water) and rain (mm) that fell on the mountain grid in hour ``i`` of the weather."""
        g = self.gfs
        p = self.gfs_on(g["precip"][i], self.T)
        t2 = self.gfs_on(g["t2m"][i], self.T)
        zs = self.gfs_on(g["zs"], self.T)
        snow, _ = TR.snowfall(p, t2, zs, self.T.z)
        return snow, p - snow

    def snow_totals(self, every: int = 1) -> np.ndarray:
        """Running total of estimated snow (mm of water) on the mountain grid after every hour: (nt, ny, nx) float16."""
        if getattr(self, "_snow", None) is None:
            g = self.gfs
            nt = g["time"].size
            acc = np.zeros(self.T.shape, dtype=np.float32)
            out = np.zeros((nt,) + self.T.shape, dtype=np.float16)
            for i in range(nt):
                acc += self.snow_step(i)[0]
                out[i] = acc
            self._snow = out
        return self._snow

    def region_totals(self) -> np.ndarray:
        """Running total of precipitation (mm) on the weather grid after every hour."""
        return np.cumsum(self.gfs["precip"], axis=0)

    # --------------------------------------------------------------------------------------------------- textures
    def tint(self, z, lo=None, hi=None) -> np.ndarray:
        """Heights -> a quiet colour by height in the theme's tones (low ground darker, high ground white)."""
        th = self.theme
        light = th.mood == "light"
        stops = ([T.mix(th.muted, th.land, 0.55), T.mix(th.muted, th.land, 0.78), T.mix(th.land, "#ffffff", 0.4), "#ffffff"] if light
                 else [T.mix(th.land, th.bg, 0.3), th.land, T.mix(th.land, th.ink, 0.35), T.mix(th.land, th.ink, 0.8)])
        cols = np.array([T.rgb(c) for c in stops], dtype=np.float32) * 255.0
        lo = float(np.percentile(z, 1)) if lo is None else lo
        hi = float(np.percentile(z, 99.5)) if hi is None else hi
        f = np.clip((z - lo) / max(hi - lo, 1.0), 0, 1) * (len(stops) - 1)
        i = np.clip(f.astype(int), 0, len(stops) - 2)
        w = (f - i)[..., None]
        return cols[i] * (1 - w) + cols[i + 1] * w

    def relief(self, terrain: Terrain, sea: bool = False, lo=None, hi=None, grey: float = 0.0, shade_x: float | None = None) -> np.ndarray:
        """The shaded relief of a height grid as a texture (ny, nx, 3), 8-bit."""
        th = self.theme
        vx = shade_x if shade_x is not None else terrain.vertical
        hs = TR.hillshade(terrain.z, terrain.dx, terrain.dy, vx)
        col = self.tint(terrain.z, lo, hi)
        if grey > 0:
            g = col.mean(axis=-1, keepdims=True)
            col = col * (1 - grey) + (g * 0.5 + 255 * 0.5) * grey
        lit = 0.42 + 0.72 * hs if th.mood == "light" else 0.25 + 0.95 * hs
        tex = col * lit[..., None]
        if sea:
            water = terrain.z <= 0
            sea_c = np.array(T.rgb(th.sea or T.mix(th.bg, th.accent2, 0.18)), dtype=np.float32) * 255.0
            tex[water] = sea_c
        return np.clip(tex, 0, 255).astype(np.uint8)

    def overlay(self, tex, value, stops, lo, hi, alpha_lo: float = 0.0, alpha_hi: float = 0.92, gamma: float = 0.6, shade=None) -> np.ndarray:
        """Lay a field in colour over a texture: nothing where it is ``lo`` or less, full colour at ``hi``.
        ``shade`` = the hillshade (0 ... 1): the colour is darkened on shaded slopes, so the relief stays readable."""
        from matplotlib.colors import LinearSegmentedColormap

        f = np.clip((np.asarray(value, dtype=np.float32) - lo) / max(hi - lo, 1e-6), 0, 1)
        col = LinearSegmentedColormap.from_list("ov", list(stops))(f)[..., :3].astype(np.float32) * 255.0
        if shade is not None:
            col = col * (0.5 + 0.62 * np.asarray(shade, dtype=np.float32))[..., None]
        a = np.where(f > 0, alpha_lo + (alpha_hi - alpha_lo) * f ** gamma, 0.0)[..., None]
        return np.clip(tex.astype(np.float32) * (1 - a) + col * a, 0, 255).astype(np.uint8)

    def fine(self, up: int = 2) -> Terrain:
        """The mountain grid ``up`` times finer (smoothly interpolated): for layers that are looked at from close by."""
        if getattr(self, "_fine", None) is None or self._fine[0] != up:
            Tm = self.T
            z = ndi.zoom(Tm.z, up, order=3, mode="nearest", grid_mode=False)
            self._fine = (up, Terrain(z, np.linspace(Tm.lat[0], Tm.lat[-1], z.shape[0]), np.linspace(Tm.lon[0], Tm.lon[-1], z.shape[1]), Tm.vertical))
        return self._fine[1]

    def shade(self) -> np.ndarray:
        """The hillshade of the mountain grid (0 ... 1)."""
        if getattr(self, "_shade", None) is None:
            self._shade = TR.hillshade(self.T.z, self.T.dx, self.T.dy, self.T.vertical)
        return self._shade

    def slope_texture(self, strength: float = 1.0) -> np.ndarray:
        """The mountain in grey with the 30-45 degree band in three warm classes (on a grid twice as fine)."""
        F = self.fine(2)
        tex = self.relief(F, grey=0.75 * strength, lo=float(np.percentile(self.T.z, 1)), hi=float(np.percentile(self.T.z, 99.5))).astype(np.float32)
        slope, _ = TR.slope_aspect(F.z, F.dx, F.dy)
        for lo, hi, c in self.slope_classes():
            m = (slope >= lo) & (slope < hi)
            col = np.array(T.rgb(c), dtype=np.float32) * 255.0
            shade = tex[m].mean(axis=-1, keepdims=True) / 255.0
            tex[m] = tex[m] * (1 - 0.8 * strength) + col * (0.55 + 0.45 * shade) * 0.8 * strength
        return np.clip(tex, 0, 255).astype(np.uint8)

    def slope_classes(self):
        return [(30.0, 35.0, "#f2c14e"), (35.0, 40.0, "#e8862e"), (40.0, 45.0001, "#c8102e")]

    def snow_stops(self):
        if self.spec.palette:                                    # a palette of the look kit, light end first
            st = list(T.PALETTES[self.spec.palette])
            return st if T.luminance(st[0]) > T.luminance(st[-1]) else st[::-1]
        return ["#dcecf7", "#a9d0ec", "#6fb1dc", "#2f7fc1", "#1d4e89"]

    def rain_stops(self):
        if self.spec.palette:
            return self.snow_stops()
        return ["#cfe6f2", "#74c4cf", "#3b97c2", "#2a62a8", "#1f2f6e", "#40246b"]

    # ------------------------------------------------------------------------------------------------- labels
    def label_points(self, n_peaks: int = 5) -> list[dict]:
        """The labels of the mountain view: the summit, the highest named peaks around it, villages and the point."""
        sp, s, n, w, e = self.spec, *self.spec.box
        mlat, mlon = (n - s) * 0.06, (e - w) * 0.06
        out = [{"kind": "summit", "name": sp.name, "lat": sp.lat, "lon": sp.lon, "ele": self.summit_z}]

        def inside(r):
            return s + mlat < r["lat"] < n - mlat and w + mlon < r["lon"] < e - mlon

        def far(r, km=2.2):
            return all(np.hypot((r["lat"] - o["lat"]) * 111.2, (r["lon"] - o["lon"]) * 111.2 * np.cos(np.radians(sp.lat))) > km for o in out)

        if sp.point:
            out.append({"kind": "point", "name": sp.point_label or "point of interest", "lat": sp.point[0], "lon": sp.point[1], "ele": self.point_z})
        peaks = sorted([r for r in self.osm if r["kind"] == "peak" and inside(r) and r["ele"] == r["ele"]], key=lambda r: -r["ele"])
        for r in peaks:
            if len([o for o in out if o["kind"] == "peak"]) >= n_peaks:
                break
            if far(r, 3.0) and r["name"].lower() not in sp.name.lower() and sp.name.lower().split()[0] not in r["name"].lower():
                out.append(r)
        for r in [r for r in self.osm if r["kind"] == "place" and inside(r)][:3]:
            if far(r, 2.5):
                out.append(r)
        for extra in sp.labels:
            out.append(dict(extra))
        return out

    def credits(self, *kinds) -> list[str]:
        """The credit lines of the layers a picture shows ("dem", "s2", "gfs", "osm", "etopo", "borders")."""
        out = []
        if "dem" in kinds:
            out.append(S.DEM_SHORT)
        rest = []
        if "s2" in kinds and self.s2 is not None:
            rest.append("Sentinel-2: " + S.text(self.s2["credit"]))
        if "gfs" in kinds and self.gfs is not None:
            rest.append("weather: " + S.GFS_CREDIT)
        if "etopo" in kinds:
            rest.append("relief: " + S.ETOPO_CREDIT)
        if "borders" in kinds:
            rest.append("borders: " + S.text(self.admin["credit"]))
        if "osm" in kinds and self.osm:
            rest.append("names: " + S.OSM_CREDIT)
        if rest:
            out.append(" · ".join(rest))
        return out


def _admin(spec: Spec, log=print) -> dict:
    """Country, district and municipality of the point from open boundaries, with the outlines the maps draw."""
    from .. import boundaries as B
    from .. import placenames as P

    la, lo = spec.point or (spec.lat, spec.lon)
    partial = False                                              # True: a part could not be read (then it is not kept)
    got = B.country_at(la, lo)
    iso, country = got if got else ("", spec.country)
    rs, rn, rw, re_ = spec.region_box
    try:
        borders = B.get("country", bbox=(rs, rn, rw, re_), detail="50m", log=lambda *_: None)["lines"]
    except Exception as err:  # noqa: BLE001  (the borders are drawn when they can be read; the map works without them)
        log(f"  country borders not read ({type(err).__name__}); the map is drawn without them")
        borders, partial = [], True
    out = {"iso": iso, "country": country, "district": "", "municipality": "", "credit": "Natural Earth"}
    pack = np.concatenate([np.vstack([ln, [[np.nan, np.nan]]]) for ln in borders]) if borders else np.zeros((0, 2))
    out["borders"] = pack.astype(np.float32)
    try:
        ctx = P.context((rw, rs, re_, rn), n_cities=5)
    except Exception as err:  # noqa: BLE001
        log(f"  country and city names not read ({type(err).__name__})")
        ctx, partial = {"countries": [], "cities": []}, True
    out["map_names"] = json.dumps({"countries": [list(c) for c in ctx["countries"][:5]], "cities": [list(c[:3]) for c in ctx["cities"]]})
    out["district_outline"] = np.zeros((0, 2), dtype=np.float32)
    out["country_outline"] = np.zeros((0, 2), dtype=np.float32)
    if iso:
        try:
            import shapely

            cg = next((g for a3, _, g in B._countries("50m") if a3 == iso), None)
            if cg is not None:
                big = max(getattr(cg, "geoms", [cg]), key=lambda g: g.area)
                out["country_outline"] = np.asarray(big.exterior.coords, dtype=np.float32)
            u = P.unit_at(iso, "admin2", la, lo)
            if u:
                out["district"] = u["name"]
                g = max(getattr(u["geom"], "geoms", [u["geom"]]), key=lambda g: g.area)
                out["district_outline"] = np.asarray(shapely.simplify(g, 0.002).exterior.coords, dtype=np.float32)
                out["credit"] = "Natural Earth; " + B.gb_credit([(iso, "ADM2")])
            m = P.unit_at(iso, "admin3", la, lo)
            if m:
                out["municipality"] = m["name"]
        except Exception as err:  # noqa: BLE001
            log(f"  district lines not read ({type(err).__name__})")
    if partial:
        out["coarse"] = 1                                        # used for this run, not kept: the next run reads it again
    log(f"  place: {out['municipality'] or '-'}, {out['district'] or '-'}, {country}")
    return out


def split_lines(pack: np.ndarray) -> list[np.ndarray]:
    """Lines packed in one array with NaN rows between them -> a list of (n, 2) arrays."""
    if pack.size == 0:
        return []
    out = []
    for seg in np.split(pack, np.nonzero(np.isnan(pack[:, 0]))[0]):
        seg = seg[~np.isnan(seg[:, 0])]
        if seg.shape[0] > 1:
            out.append(seg)
    return out
