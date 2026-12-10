"""Polar vortex: the winter stratosphere over the North Pole, day by day, and the wind that tells when it breaks.

Data: ERA5 reanalysis (Copernicus Climate Change Service / ECMWF), 10 hPa or 50 hPa geopotential height, temperature
and west-to-east wind, read without a key from the public Google Cloud copies: the WeatherBench 2 copy (hourly, 0.7
degrees, winters 1959-60 to 2021-22: daily means) and the ARCO-ERA5 store (0.25 degrees, later winters: the 00 UTC
analysis of each day). Three winters ship with the repository as small reduced files.

The map looks down on the North Pole. The chart is the textbook measure of a sudden stratospheric warming: the wind
along the 60 N circle at 10 hPa, averaged round the globe. Above zero it blows from the west and the vortex holds;
when it falls below zero in winter, the vortex has broken down.
"""
from __future__ import annotations

import numpy as np

from . import core as K
from ..styles import common as C

TITLE = "Polar vortex"
WB2 = "gs://weatherbench2/datasets/era5/1959-2023_01_10-full_37-1h-512x256_equiangular_conservative.zarr"
ARCO = "gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"
G0 = 9.80665
VARS = {"height": ("geopotential", "z"), "temperature": ("temperature", "t"), "wind": ("u_component_of_wind", "u")}
CREDIT = "ERA5 reanalysis: Copernicus Climate Change Service / ECMWF (contains modified Copernicus Climate Change Service information)"
SHIPPED = (2017, 2019, 2020)                           # winters (the year they start) that ship at 10 hPa
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

PARAMS = {
    "winter": dict(default="2020-21", help='the winter, as "2020-21" or the year it starts (1959 to now)'),
    "level": dict(default=10, help="pressure level in hPa: 10 (about 31 km up) or 50 (about 20 km)"),
    "variable": dict(default="height", help="what the map shows", choices=["height", "temperature", "wind"]),
    "start": dict(default="12-01", help="first day of the animation, month-day (the data run 1 November to 31 March)"),
    "end": dict(default="02-28", help="last day of the animation, month-day"),
    "boundaries": dict(default="country", help="coast only (none) or coast and country borders (country)", choices=["country", "none"]),
}
PRESETS = {
    "ssw_2021": dict(title="The polar vortex breaks down: winter 2020-21",
                     blurb="The 10 hPa vortex is pushed off the pole and torn; the wind at 60° N turns easterly on 5 January 2021.",
                     params=dict(winter="2020-21", variable="height")),
    "stable_2020": dict(title="The polar vortex holds: winter 2019-20",
                        blurb="For contrast: a cold, round vortex that sits on the pole all winter; the wind never reverses.",
                        params=dict(winter="2019-20", variable="height")),
    "split_2018": dict(title="The polar vortex splits in two: February 2018",
                       blurb="Temperature at 10 hPa: the cap over the pole warms by tens of degrees in days as the vortex splits.",
                       params=dict(winter="2017-18", variable="temperature", start="01-15", end="03-15")),
}


def listing() -> str:
    return ("Shipped winters at 10 hPa (no download): " + ", ".join(f"{y}-{str(y + 1)[2:]}" for y in SHIPPED) + ".\n"
            "Other winters to 2021-22 are read from the WeatherBench 2 copy of ERA5 (about 80 small reads per variable, a few minutes).\n"
            "Winters from 2022-23 are read from ARCO-ERA5 at 00 UTC (one large read per day and variable: slow, tens of minutes).")


def winter_year(text) -> int:
    """"2020-21", "2020/21", 2020 -> 2020 (the year the winter starts)."""
    import re

    m = re.search(r"(19|20)\d{2}", str(text))
    if not m:
        raise ValueError(f'winter must look like "2020-21" (got {text!r})')
    return int(m.group(0))


# ------------------------------------------------------------------------------------------------------------- the data
def _open(url: str):
    try:
        import xarray as xr
    except ImportError as err:  # pragma: no cover
        raise ImportError("reading ERA5 from the cloud needs xarray, zarr and gcsfs: pip install zarr gcsfs") from err
    try:
        return xr.open_zarr(url, storage_options={"token": "anon"}, chunks=None, consolidated=True)
    except Exception:  # noqa: BLE001  (a store without consolidated metadata)
        return xr.open_zarr(url, storage_options={"token": "anon"}, chunks=None)


def _block(a: np.ndarray, fy: int, fx: int) -> np.ndarray:
    """Mean over blocks of fy x fx cells of the last two axes (the edges that do not fill a block are cut)."""
    ny, nx = a.shape[-2] // fy * fy, a.shape[-1] // fx * fx
    return a[..., :ny, :nx].reshape(*a.shape[:-2], ny // fy, fy, nx // fx, fx).mean(axis=(-3, -1))


def read_winter(year: int, level: int, log=print, threads: int = 6) -> dict:
    """One winter (1 November to 31 March) of one level from ERA5 in the cloud, reduced to a small northern grid.

    Returns dict(day (datetime64[D]), lat (north first), lon, z (km), t (deg C), u (m/s) each (days, lat, lon),
    u60 (days,) the zonal-mean wind at 60 N and 10 hPa, source, daily)."""
    from concurrent.futures import ThreadPoolExecutor

    days = np.arange(np.datetime64(f"{year}-11-01"), np.datetime64(f"{year + 1}-04-01"))
    use_wb2 = np.datetime64(f"{year + 1}-03-31") <= np.datetime64("2023-01-09")
    ds = _open(WB2 if use_wb2 else ARCO)
    last = np.datetime64(ds.time.values[-1], "D")
    stop = ds.attrs.get("valid_time_stop")
    if stop:
        last = min(last, np.datetime64(str(stop)[:10]))
    if days[-1] > last:
        days = days[days <= last]
        if len(days) < 40:
            raise ValueError(f"winter {year}-{str(year + 1)[2:]} is not in the ERA5 store yet (it ends {last})")
        log(f"the store ends on {last}: this winter stops there")
    K.disk_check(30e6, f"ERA5 winter {year}")
    out = {}
    if use_wb2:                                                   # (time, level, longitude, latitude), hourly, 512 x 256
        lat, lon = ds.latitude.values, ds.longitude.values
        north = lat >= -0.01
        fy, fx = 2, 4
        w60 = np.interp(60.0, lat, np.arange(len(lat)))
        j0 = int(np.floor(w60))
        pairs = [days[i:i + 2] for i in range(0, len(days), 2)]

        def one(job):
            name, lev, pair = job
            a = ds[name].sel(time=slice(pair[0], pair[-1] + np.timedelta64(23, "h")), level=lev).values       # (hours, lon, lat)
            a = a.reshape(len(pair), 24, *a.shape[1:]).mean(axis=1).transpose(0, 2, 1)                       # (days, lat, lon)
            return name, lev, pair[0], a

        jobs = [(VARS[v][0], level, p) for v in VARS for p in pairs]
        if level != 10:
            jobs += [("u_component_of_wind", 10, p) for p in pairs]
        log(f"reading ERA5 (WeatherBench 2 copy), winter {year}-{str(year + 1)[2:]}, {level} hPa: {len(jobs)} reads")
        got = {}
        with ThreadPoolExecutor(threads) as ex:
            for name, lev, d0, a in ex.map(one, jobs):
                got[(name, lev, d0)] = a
        for v, (name, short) in VARS.items():
            full = np.concatenate([got[(name, level, p[0])] for p in pairs])
            out[short] = _block(full[:, north, :], fy, fx)[:, ::-1]
        u10 = np.concatenate([got[("u_component_of_wind", 10, p[0])] for p in pairs])
        zm = u10.mean(axis=2)
        out["u60"] = zm[:, j0] * (1 - (w60 - j0)) + zm[:, j0 + 1] * (w60 - j0)
        out["lat"] = _block(np.broadcast_to(lat[north][:, None], (north.sum(), 4)), fy, 4)[:, 0][::-1]
        out["lon"] = _block(np.broadcast_to(lon[None, :], (2, len(lon))), 2, fx)[0]
        out["source"], out["daily"] = "ERA5 (WeatherBench 2 copy), daily means of 24 hourly fields", "daily mean"
    else:                                                         # (time, level, latitude, longitude), 0.25 degrees, 00 UTC
        lat, lon = ds.latitude.values, ds.longitude.values
        north = lat >= -0.01
        fy, fx = 5, 10
        j60 = int(np.argmin(np.abs(lat - 60.0)))

        def one(job):
            name, d = job
            a = ds[name].sel(time=d.astype("datetime64[ns]")).sel(level=[10, level] if level != 10 else [10]).values   # (levels, lat, lon)
            return name, d, _block(a[-1][north], fy, fx), float(a[0][j60].mean())

        jobs = [(VARS[v][0], d) for v in VARS for d in days]
        log(f"reading ERA5 (ARCO-ERA5), winter {year}-{str(year + 1)[2:]}, {level} hPa at 00 UTC: {len(jobs)} large reads (slow)")
        got = {}
        with ThreadPoolExecutor(threads) as ex:
            for name, d, a, u in ex.map(one, jobs):
                got[(name, d)] = (a, u)
        for v, (name, short) in VARS.items():
            out[short] = np.stack([got[(name, d)][0] for d in days])
        out["u60"] = np.array([got[("u_component_of_wind", d)][1] for d in days])
        out["lat"] = _block(np.broadcast_to(lat[north][:, None], (north.sum(), 10)), fy, 10)[:, 0]
        out["lon"] = _block(np.broadcast_to(lon[None, :], (5, len(lon))), 5, fx)[0]
        out["source"], out["daily"] = "ERA5 (ARCO-ERA5), the 00 UTC analysis of each day", "00 UTC"
    out["z"] = out["z"] / G0 / 1000.0
    out["t"] = out["t"] - 273.15
    out["day"] = days
    return out


def save_winter(d: dict, path) -> None:
    """16-bit copies: height to 1 m, temperature to 0.01 K, wind to 0.01 m/s."""
    np.savez_compressed(path, z=np.round(d["z"] * 1000).astype(np.uint16), t=np.round(d["t"] * 100).astype(np.int16),
                        u=np.round(d["u"] * 100).astype(np.int16), u60=d["u60"].astype(np.float32), lat=d["lat"].astype(np.float32),
                        lon=d["lon"].astype(np.float32), day=d["day"].astype("datetime64[D]").astype(np.int32), source=str(d["source"]),
                        daily=str(d["daily"]), credit=CREDIT)


def load_winter(path) -> dict:
    with np.load(path, allow_pickle=False) as f:
        return dict(z=f["z"].astype(np.float32) / 1000.0, t=f["t"].astype(np.float32) / 100.0, u=f["u"].astype(np.float32) / 100.0,
                    u60=f["u60"].astype(float), lat=f["lat"].astype(float), lon=f["lon"].astype(float),
                    day=f["day"].astype("datetime64[D]"), source=str(f["source"]), daily=str(f["daily"]))


def winter(year: int, level: int = 10, log=print) -> dict:
    """A winter's fields: the shipped file, else the cache, else read from the cloud (and cached)."""
    name = f"vortex_{year}_{level}hPa.npz"
    if level == 10 and year in SHIPPED:
        p = K.shipped(name, log)
        if p is not None:
            return load_winter(p)
    p = K.work() / "vortex" / name
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        save_winter(read_winter(year, level, log), p)
    return load_winter(p)


def reversals(day: np.ndarray, u60: np.ndarray) -> list[np.datetime64]:
    """The days on which the 60 N, 10 hPa zonal-mean wind turns from westerly to easterly. After Charlton and Polvani
    (2007) a new event needs at least 20 westerly days in a row before it; final warmings in spring are not told
    apart here."""
    out, west = [], 99
    for i in range(1, len(u60)):
        if u60[i] < 0:
            if u60[i - 1] >= 0 and west >= 20:
                out.append(day[i])
            west = 0
        else:
            west += 1
    return out


def nice_day(d) -> str:
    d = np.datetime64(d, "D").astype(object)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


# ------------------------------------------------------------------------------------------------------------ the scene
class Vortex(K.Scene):
    topic = "vortex"

    def __init__(self, winter="2020-21", level=10, variable="height", start="12-01", end="02-28", boundaries="country", log=print):
        self.log, self.boundaries, self.variable, self.level = log, boundaries, variable, int(level)
        if self.level not in (10, 50):
            raise ValueError("level must be 10 or 50 (hPa)")
        self.year = winter_year(winter)
        d = globals()["winter"](self.year, self.level, log)

        def date(md, default_year):
            m, dd = (int(v) for v in str(md).replace("/", "-").split("-")[-2:])
            if m == 2 and dd > 28:
                dd = 28
            return np.datetime64(f"{self.year if m >= 7 else self.year + 1}-{m:02d}-{dd:02d}")
        a, b = date(start, 0), date(end, 1)
        keep = (d["day"] >= a) & (d["day"] <= b)
        if keep.sum() < 10:
            raise ValueError(f"start = {start!r}, end = {end!r} leave fewer than ten days; the data run {d['day'][0]} to {d['day'][-1]}")
        self.day = d["day"][keep]
        self.u60_all, self.day_all = d["u60"], d["day"]
        self.u60 = d["u60"][keep]
        self.lat, self.lon = d["lat"], d["lon"]
        short = VARS[variable][1]
        self.field = d[short][keep]
        self.daily, self.source = d["daily"], d["source"]
        wgt = np.cos(np.radians(self.lat))[:, None] * (self.lat >= 60)[:, None] * np.ones((1, len(self.lon)))
        self.cap_t = (d["t"][keep] * wgt).sum(axis=(1, 2)) / wgt.sum()                       # mean temperature north of 60 N
        self.steps = len(self.day)
        self.events = [e for e in reversals(d["day"], d["u60"]) if e.astype(object).month in (11, 12, 1, 2, 3)]
        mid = [e for e in self.events if e.astype(object).month in (12, 1, 2)] or self.events
        alt = f"{self.level} hPa (about {31 if self.level == 10 else 20} km up)"
        w = f"{self.year}-{str(self.year + 1)[2:]}"
        what = {"height": "height of the pressure surface", "temperature": "temperature", "wind": "west-to-east wind"}[variable]
        if mid:
            self.title = f"The polar vortex breaks down: winter {w}"
            self.poster_pos = float(np.clip(np.searchsorted(self.day, mid[0]), 0, self.steps - 1))
        else:
            self.title = f"The polar vortex holds: winter {w}"
            self.poster_pos = float(np.clip(np.searchsorted(self.day, np.datetime64(f"{self.year + 1}-01-15")), 0, self.steps - 1))
        self.subtitle = f"Seen from above the North Pole: {what} at {alt}, ERA5, {self.daily} of each day. The dashed ring is 60° N."
        self.stem = f"vortex_{self.year}_{self.level}hPa_{variable}"
        jan = self.day_all.astype("datetime64[M]").astype(int) % 12
        djf = np.isin(jan, (11, 0, 1))
        k_min, k_max = int(np.argmin(np.where(djf, self.u60_all, np.inf))), int(np.argmax(np.where(djf, self.u60_all, -np.inf)))
        self.facts = dict(winter=w, level_hPa=self.level, variable=variable, days=[str(self.day[0]), str(self.day[-1])], sampling=self.daily,
                          wind_reverses_on=[str(e) for e in self.events],
                          u60_10hPa_min_dec_feb=dict(value=round(float(self.u60_all[k_min]), 1), day=str(self.day_all[k_min])),
                          u60_10hPa_max_dec_feb=dict(value=round(float(self.u60_all[k_max]), 1), day=str(self.day_all[k_max])),
                          polar_cap_temperature_c=dict(min=round(float(self.cap_t.min()), 1), max=round(float(self.cap_t.max()), 1),
                                                       warmest_day=str(self.day[int(np.argmax(self.cap_t))])))
        self.credits = [CREDIT + f"; {self.source}", "Coast and borders: Natural Earth (public domain)"]
        self._static = {}
        self.setup_colours()

    def setup_colours(self) -> None:
        import cmocean

        f = self.field[:, self.lat >= 20]
        if self.variable == "height":
            step = 0.4 if self.level == 10 else 0.2
            lo, hi = np.floor(np.percentile(f, 0.5) / step) * step, np.ceil(np.percentile(f, 99.8) / step) * step
            if self.level == 10:                                     # one scale for every winter, so two winters can be compared
                lo, hi = 27.6, 32.4
            self.levels, self.cmap, self.unit, self.fmt = np.arange(lo, hi + step / 2, step), cmocean.cm.ice, "km", "{:.1f}"
            self.label = f"Height of the {self.level} hPa surface (km): low in the vortex"
        elif self.variable == "temperature":
            lo, hi = np.floor(np.percentile(f, 0.5) / 5) * 5, np.ceil(np.percentile(f, 99.8) / 5) * 5
            if self.level == 10:
                lo, hi = -85.0, 5.0
            self.levels, self.cmap, self.unit, self.fmt = np.arange(lo, hi + 2.5, 5.0), cmocean.cm.thermal, "°C", "{:.0f}"
            self.label = f"Temperature at {self.level} hPa (°C)"
        else:
            m = np.ceil(np.percentile(np.abs(f), 99.8) / 10) * 10
            self.levels, self.cmap, self.unit, self.fmt = np.arange(-m, m + 5, 10.0), K.dark_diverging(), "m/s", "{:+.0f}"
            self.label = f"West-to-east wind at {self.level} hPa (m/s): orange from the west, blue from the east"

    def timeline(self, fast, fps):
        return K.linear_timeline(self.steps, fps, (7.0 if fast else 22.0) * self.steps / 90.0, 1.5 if fast else 3.0)

    def static(self, scale: float) -> dict:
        key = round(scale, 3)
        if key in self._static:
            return self._static[key]
        w, h = int(round(K.MAP[2] * scale)), int(round(K.MAP[3] * scale))
        R = 2 * 6371000.0 * np.sin(np.radians(80.0) / 2)             # the map ends at 10 N
        proj = "+proj=laea +lat_0=90 +lon_0=0 +R=6371000"
        g = C.MapGrid.fit(proj, 0.0, 0.0, 2 * R * w / h * 1.04, w, h)
        lon, lat = g.lonlat()
        X = (np.arange(w) + 0.5 - w / 2) * g.mpp
        Y = (h / 2 - (np.arange(h) + 0.5)) * g.mpp
        rr = np.hypot(*np.meshgrid(X, Y))
        disc = np.clip((R - rr) / (2.5 * g.mpp), 0, 1).astype(np.float32)
        from .. import boundaries as B

        sets = [(B.get("coast", bbox=(8, 90, -180, 180), detail="110m")["lines"], "#f1ede4", 1.1 * scale, 0.75)]
        if self.boundaries != "none":
            sets.append((B.get("country", bbox=(8, 90, -180, 180), detail="110m")["lines"], "#f1ede4", 0.6 * scale, 0.35))
        th = np.linspace(-180, 180, 361)
        grat = [np.c_[th, np.full_like(th, la)] for la in (30.0,)] + [np.c_[np.full(60, lo), np.linspace(10, 88, 60)] for lo in range(-180, 180, 30)]
        sets.append((grat, "#9aa3b8", 0.6 * scale, 0.35))
        st = dict(grid=g, disc=disc, lines=K.line_layer(g, sets), lat=np.nan_to_num(lat, nan=0.0), lon=np.nan_to_num(lon, nan=0.0), R=R)
        # the sample positions of every pixel in the data grid (lat north first; lon wraps)
        dlat, dlon = self.lat[1] - self.lat[0], self.lon[1] - self.lon[0]
        st["iy"] = (st["lat"] - self.lat[0]) / dlat
        st["ix"] = ((st["lon"] - self.lon[0]) % 360) / dlon
        ring = np.c_[th, np.full_like(th, 60.0)]
        rx, ry = g.xy(ring[:, 0], ring[:, 1])
        st["ring"] = (rx / scale, ry / scale)
        st["labels"] = [(n, *(float(v) / scale for v in g.xy(lo, la))) for n, la, lo in
                        (("EUROPE", 50, 15), ("ASIA", 50, 95), ("NORTH AMERICA", 46, -100), ("Pacific", 30, -170), ("Atlantic", 32, -40), ("Greenland", 73, -41))]
        self._static[key] = st
        return st

    def sample(self, st: dict, pos: float) -> np.ndarray:
        i = int(np.clip(np.floor(pos), 0, self.steps - 1))
        t = float(pos - i)
        f = self.field[i] if (t < 1e-6 or i + 1 >= self.steps) else self.field[i] * (1 - t) + self.field[i + 1] * t
        pad = np.concatenate([f, f[:, :2]], axis=1)                    # wrap in longitude
        return C.ndi.map_coordinates(pad, [np.clip(st["iy"], 0, len(self.lat) - 1), st["ix"]], order=3, mode="nearest").astype(np.float32)

    def draw(self, pos: float, path, scale: float = 1.0):
        from matplotlib.colors import ListedColormap

        st = self.static(scale)
        f = self.sample(st, pos)
        lev = self.levels
        n = len(lev) - 1
        band = np.clip(np.digitize(f, lev) - 1, 0, n - 1)
        cols = self.cmap(np.linspace(0.04, 0.98, n))[:, :3].astype(np.float32)
        rgb = cols[band]
        height = C.ndi.gaussian_filter(band.astype(np.float32), 1.2 * scale)
        shade = C.hillshade(height, 315, 45, zfactor=1.6 / scale)
        rgb = np.clip(rgb * (0.72 + 0.4 * shade[..., None]), 0, 1)
        img = np.broadcast_to(C.rgb(C.BG), rgb.shape).copy()
        img = C.over(img, rgb, st["disc"])
        img = K.put(img, st["lines"])
        fig, ax = C.canvas(K.W, K.H, scale=scale)
        K.header(ax, self.title, self.subtitle)
        C.show(ax, img, K.MAP[0], K.MAP[1], K.MAP[2], K.MAP[3])
        # contour lines on the band edges (every second one labelled by the colour bar)
        k = max(1, int(round(3 * scale)))
        xs = K.MAP[0] + (np.arange(f.shape[1])[::k] + 0.5) / scale
        ys = K.MAP[1] + (np.arange(f.shape[0])[::k] + 0.5) / scale
        fm = np.where(st["disc"][::k, ::k] > 0.5, C.ndi.gaussian_filter(f, 1.0 * scale)[::k, ::k], np.nan)
        ax.contour(xs, ys, fm, levels=lev[1:-1], colors=["#0b1020"], linewidths=0.7, alpha=0.55, zorder=3)
        if self.variable == "wind":
            ax.contour(xs, ys, fm, levels=[0.0], colors=[C.INK], linewidths=1.6, zorder=3)
        ax.plot(K.MAP[0] + st["ring"][0], K.MAP[1] + st["ring"][1], color=C.AMBER, lw=2.0, ls=(0, (6, 5)), zorder=5)
        for name, x, y in st["labels"]:
            C.halo(C.text(ax, K.MAP[0] + x, K.MAP[1] + y, name, 16, colour="#e8e2d2", ha="center", zorder=6, style="italic" if name[1].islower() else "normal"), 2.6)
        C.halo(C.text(ax, K.MAP[0] + st["ring"][0][180] + 8, K.MAP[1] + st["ring"][1][180] + 22, "60° N", 15, colour=C.AMBER, zorder=6), 2.4)
        i = int(np.clip(round(pos), 0, self.steps - 1))
        d = self.day[i].astype(object)
        y = K.clock(ax, f"{d.day} {MONTHS[d.month - 1]}", f"{d.year} · {self.daily}")
        u = float(np.interp(pos, np.arange(self.steps), self.u60))
        east = u < 0
        y = K.counter(ax, f"{u:+.0f} m/s".replace("-", "−"), "wind along the 60° N ring at 10 hPa, averaged round the globe: "
                      + ("it blows from the EAST: reversed" if east else "it blows from the west"), y + 6,
                      colour="#6fc3ff" if east else C.INK)
        tc = float(np.interp(pos, np.arange(self.steps), self.cap_t))
        y = K.counter(ax, f"{tc:.0f} °C".replace("-", "−"), f"mean temperature north of 60° N at {self.level} hPa", y)
        ticks = [(j, f"1 {MONTHS[dd.astype(object).month - 1]}") for j, dd in enumerate(self.day) if dd.astype(object).day == 1]
        marks = [(int(np.searchsorted(self.day, e)), nice_day(e)[:-5]) for e in self.events if self.day[0] <= e <= self.day[-1]]
        top = max(60.0, float(np.ceil(self.u60.max() / 10) * 10))
        bot = min(-20.0, float(np.floor(self.u60.min() / 10) * 10))
        K.line_chart(ax, y + 34, 170, np.arange(self.steps), self.u60, pos, "Wind at 60° N, 10 hPa (m/s): below zero = reversed",
                     ylim=(bot, top), zero=True, xticks=ticks, yticks=[v for v in (-20, 0, 20, 40, 60) if bot <= v <= top], marks=marks)
        yb = y + 34 + 170 + 66
        K.colourbar(ax, yb, ListedColormap(cols), 0, n, [], self.label)
        from .population import _relabel

        every = max(1, int(np.ceil(n / 7)))
        _relabel(ax, yb, [self.fmt.format(v) for v in lev[::every]], [j / n for j in range(0, n + 1, every)])
        K.notes(ax, [("note", "Not literal: the shading only lifts the colour steps, it is not ground relief. "
                      + ("Each day is the 00 UTC analysis. " if self.daily == "00 UTC" else "") + "Between two days the map is blended."),
                     ("data", "; ".join(self.credits))], size=15)
        return K.finish(fig, ax, path, self.author)


def build(log=print, **params) -> Vortex:
    return Vortex(log=log, **params)
