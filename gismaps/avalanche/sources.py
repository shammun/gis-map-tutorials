"""gismaps.avalanche.sources: every input of the mountain film, read from free public sources. No key, no account.

=====================  ==========================================================  ==============================
what                   where it comes from                                         licence / credit
=====================  ==========================================================  ==============================
heights, 30 m          Copernicus DEM GLO-30, cloud-optimised GeoTIFF tiles on     free, credit required: see
                       AWS Open Data (``copernicus-dem-30m``)                      ``DEM_CREDIT``
heights, 1.8 km        ETOPO 2022, 60 arc-seconds, NOAA NCEI, through OPeNDAP      public domain
heights, 18 km         ETOPO 2022 on a 10-minute grid (shipped with the glass      public domain
                       stack recipe): the globe
satellite pictures     Sentinel-2 L2A from the Earth Search STAC catalogue         Copernicus Sentinel data,
                       (Element 84), files on AWS Open Data                        free and open
weather                NOAA GFS analysis, 0.25 degrees, hourly, published as an    CC BY 4.0, dynamical.org
                       Icechunk / Zarr store by dynamical.org                      (NOAA data: public domain)
peaks, villages,       OpenStreetMap through the Overpass API                      ODbL: "© OpenStreetMap
camps                                                                              contributors"
borders, districts     Natural Earth and geoBoundaries (``gismaps.boundaries``)    public domain / per layer
=====================  ==========================================================  ==============================

Everything read is kept in the work folder (``GISMAPS_WORK``, default ``./gismaps_work``) as small ``.npz`` files, so a
second run reads nothing again. For the preset events a reduced copy of all inputs is shipped in ``data/avalanche/``;
it is used when a live read fails (no network, a busy server), and a line says so.
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

from .. import data as _data

GROUP = "avalanche"
UA = {"User-Agent": _data.USER_AGENT}
DEM_URL = "https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif"
DEM_CREDIT = ("Copernicus DEM GLO-30: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH "
              "2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved")
DEM_SHORT = "Copernicus DEM GLO-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA"
ETOPO_DAP = "https://www.ngdc.noaa.gov/thredds/dodsC/global/ETOPO2022/60s/60s_surface_elev_netcdf/ETOPO_2022_v1_60s_N90W180_surface.nc"
ETOPO_CREDIT = "ETOPO 2022 (NOAA NCEI)"
STAC = "https://earth-search.aws.element84.com/v1"
GFS_STAC = "https://stac.dynamical.org/noaa-gfs-analysis/collection.json"
GFS_CREDIT = "NOAA GFS analysis via dynamical.org (CC BY 4.0)"
OSM_CREDIT = "© OpenStreetMap contributors, ODbL"
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter")
NOMINATIM = "https://nominatim.openstreetmap.org/search"
GFS_VARS = {"precip": "precipitation_surface", "t2m": "temperature_2m", "ps": "pressure_surface"}


def s2_credit(years) -> str:
    """The credit line the Copernicus licence asks for: "contains modified Copernicus Sentinel data <year>"."""
    ys = sorted({int(y) for y in years})
    return "contains modified Copernicus Sentinel data " + (str(ys[0]) if len(ys) == 1 else f"{ys[0]}-{ys[-1]}")


def work(key: str = "") -> Path:
    p = Path(os.environ.get("GISMAPS_WORK", "gismaps_work")) / GROUP / key
    p.mkdir(parents=True, exist_ok=True)
    return p


def _save(path: Path, **arrays) -> Path:
    """Write to a private temporary file, then rename it into place in one step (two processes never share it)."""
    tmp = path.with_name(f"{path.stem}.{os.getpid()}.{time.time_ns() % 10**9}.part.npz")
    try:
        np.savez_compressed(tmp, **arrays)
        for i in range(20):                                      # (Windows: a reader may hold the old file a moment)
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if i == 19:
                    raise
                time.sleep(0.5)
    finally:
        if tmp.exists():
            tmp.unlink()
    return path


def _pid_alive(pid: int) -> bool:
    """True unless the process is certainly gone (never sends a signal: on Windows os.kill would end it)."""
    if pid == os.getpid():
        return True
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        h = k32.OpenProcess(0x1000, False, pid)
        if not h:
            return ctypes.get_last_error() != 87
        try:
            code = wintypes.DWORD()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except OSError:
        return True


def _take(lock: Path, done: Path, log=print, timeout: float = 3600.0) -> bool:
    """Take the right to make ``done`` (an O_EXCL lock file holding our pid). Returns False when ``done`` appeared while
    waiting for another process that was making it (then just read it). A lock left by a process that ended is removed."""
    t0, said = time.time(), False
    while True:
        if done.exists():
            return False
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(str(os.getpid()))
            return True
        except FileExistsError:
            try:
                pid = int(lock.read_text(encoding="utf-8").split()[0])
            except (OSError, ValueError, IndexError):
                pid = None
            if pid is not None and not _pid_alive(pid):
                try:
                    lock.unlink()
                except OSError:
                    pass
                continue
            if not said:
                log(f"  another process is reading {done.name}; waiting for it")
                said = True
            if time.time() - t0 > timeout:
                raise TimeoutError(f"{done.name}: still being made by process {pid}")
            time.sleep(1.0)


def _load(path: Path) -> dict:
    with np.load(path, allow_pickle=False) as f:
        return {k: f[k] for k in f.files}


def _meta(d: dict) -> dict:
    return json.loads(str(d["meta"])) if "meta" in d else {}


def _http(url: str, data: bytes | None = None, timeout: float = 120) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=UA), timeout=timeout) as r:
        return r.read()


# ------------------------------------------------------------------------------------------------------------ place
def geocode(place: str) -> tuple[float, float, str]:
    """A mountain or a place by name -> (lat, lon, the name found), from OpenStreetMap's Nominatim search."""
    q = urllib.parse.urlencode({"q": place, "format": "jsonv2", "limit": 5, "accept-language": "en"})
    rows = json.loads(_http(f"{NOMINATIM}?{q}", timeout=40).decode("utf-8"))
    if not rows:
        raise ValueError(f"no place called {place!r} was found: give lat, lon instead")
    best = next((r for r in rows if r.get("type") in ("peak", "volcano", "mountain_range", "glacier")), rows[0])
    return float(best["lat"]), float(best["lon"]), best.get("name") or place


def box_around(lat: float, lon: float, ew_km: float, ns_km: float) -> tuple:
    """(south, north, west, east) of a box of ``ew_km`` by ``ns_km`` kilometres centred on a point."""
    dlat = ns_km / 2 / 111.195
    dlon = ew_km / 2 / (111.195 * np.cos(np.radians(lat)))
    return (lat - dlat, lat + dlat, lon - dlon, lon + dlon)


# ---------------------------------------------------------------------------------------------------------- heights
def _tile_name(lat0: int, lon0: int) -> str:
    return (f"Copernicus_DSM_COG_10_{'N' if lat0 >= 0 else 'S'}{abs(lat0):02d}_00_"
            f"{'E' if lon0 >= 0 else 'W'}{abs(lon0):03d}_00_DEM")


def dem(bbox, res_m: float = 30.0, log=print) -> dict:
    """Heights of the Copernicus DEM GLO-30 for a box (south, north, west, east), on a grid of about ``res_m`` metres.

    Only the part of each one-degree tile that the box touches is read (cloud-optimised GeoTIFF, anonymous).
    Returns ``{"z": (ny, nx) metres, north first, "lat": (ny,), "lon": (nx,), "credit": text}``.
    """
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds
    from scipy import ndimage as ndi

    s, n, w, e = bbox
    step_lat = res_m / 111_195.0
    step_lon = res_m / (111_195.0 * np.cos(np.radians((s + n) / 2)))
    lat = np.arange(n, s, -step_lat)
    lon = np.arange(w, e, step_lon)
    z = np.zeros((lat.size, lon.size), dtype=np.float32)
    t0 = time.perf_counter()
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", AWS_NO_SIGN_REQUEST="YES", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2"):
        for la in range(int(np.floor(s)), int(np.floor(n)) + 1):
            for lo in range(int(np.floor(w)), int(np.floor(e)) + 1):
                url = DEM_URL.format(name=_tile_name(la, lo))
                try:
                    ds = rasterio.open(url)
                except Exception:  # noqa: BLE001   (no tile: open sea)
                    continue
                with ds:
                    b = (max(w, lo), max(s, la), min(e, lo + 1), min(n, la + 1))
                    win = from_bounds(*b, ds.transform).round_offsets().round_lengths()
                    shrink = max(1.0, res_m / 30.0)
                    shape = (max(2, int(win.height / shrink)), max(2, int(win.width / shrink)))
                    a = ds.read(1, window=win, out_shape=shape, resampling=Resampling.average if shrink > 1.5 else Resampling.bilinear)
                    wt = ds.window_transform(win)
                    tlat = wt.f + (np.arange(shape[0]) + 0.5) * wt.e * win.height / shape[0]
                    tlon = wt.c + (np.arange(shape[1]) + 0.5) * wt.a * win.width / shape[1]
                rr = np.nonzero((lat <= b[3]) & (lat >= b[1]))[0]
                cc = np.nonzero((lon >= b[0]) & (lon <= b[2]))[0]
                if not rr.size or not cc.size:
                    continue
                fr = (tlat[0] - lat[rr]) / (tlat[0] - tlat[-1]) * (shape[0] - 1)
                fc = (lon[cc] - tlon[0]) / (tlon[-1] - tlon[0]) * (shape[1] - 1)
                R, C = np.meshgrid(fr, fc, indexing="ij")
                z[np.ix_(rr, cc)] = ndi.map_coordinates(a.astype(np.float32), [R, C], order=1, mode="nearest")
    log(f"  heights: Copernicus DEM GLO-30, {z.shape[1]} x {z.shape[0]} points of {res_m:g} m, "
        f"{z.min():.0f} to {z.max():.0f} m ({time.perf_counter() - t0:.0f} s)")
    return {"z": z, "lat": lat, "lon": lon, "credit": DEM_CREDIT}


def relief_region(bbox, log=print) -> dict:
    """Heights of land and sea floor for a large box, 60 arc-seconds (about 1.8 km): ETOPO 2022 through OPeNDAP.
    Falls back to the 10-minute grid shipped with the glass-stack recipe."""
    import xarray as xr

    s, n, w, e = bbox
    t0 = time.perf_counter()
    for engine in ("netcdf4", "pydap", "pydap", "netcdf4"):
        try:
            with xr.open_dataset(ETOPO_DAP, engine=engine) as ds:
                a = ds["z"].sel(lat=slice(s, n), lon=slice(w, e)).load()
            z = a.values[::-1].astype(np.float32)
            log(f"  regional heights: ETOPO 2022 60 s, {z.shape[1]} x {z.shape[0]} points ({time.perf_counter() - t0:.0f} s)")
            return {"z": z, "lat": a["lat"].values[::-1].copy(), "lon": a["lon"].values.copy(), "credit": ETOPO_CREDIT}
        except Exception as err:  # noqa: BLE001
            why = f"{type(err).__name__}: {str(err)[:120]}"
    log(f"  ETOPO 60 s could not be read ({why}) -> the shipped 10-minute grid is used")
    g = globe_relief()
    i = np.nonzero((g["lat"] >= s) & (g["lat"] <= n))[0]
    j = np.nonzero((g["lon"] >= w) & (g["lon"] <= e))[0]
    return {"z": g["z"][np.ix_(i, j)], "lat": g["lat"][i], "lon": g["lon"][j], "credit": ETOPO_CREDIT, "coarse": 1}


def globe_relief() -> dict:
    """Heights of the whole Earth on a 10 arc-minute grid (ETOPO 2022), north first: the globe of the opening."""
    import xarray as xr

    with xr.open_dataset(_data.path("glass_stack", "etopo2022_10min.nc", log=lambda *_: None)) as ds:
        z, lat, lon = ds["z"].values.astype(np.float32), ds["lat"].values, ds["lon"].values
    if lat[0] < lat[-1]:
        z, lat = z[::-1], lat[::-1]
    return {"z": z, "lat": lat.copy(), "lon": lon.copy(), "credit": ETOPO_CREDIT}


# -------------------------------------------------------------------------------------------------------- satellite
def _s2_read(item, names, bbox, shape):
    """Bands of one Sentinel-2 item on a latitude/longitude grid of ``shape`` over the box, as reflectance (0 ... 1).

    Each band is read in its own map projection (UTM) for the box only, at about the wanted pixel size (the file's
    overviews make that a small read), and then laid on the latitude/longitude grid."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.warp import reproject, transform_bounds
    from rasterio.windows import Window
    from rasterio.windows import from_bounds as win_from_bounds

    s, n, w, e = bbox
    tr = from_bounds(w, s, e, n, shape[1], shape[0])
    offset = 0.0 if item.properties.get("earthsearch:boa_offset_applied", False) else -1000.0
    want_m = (n - s) * 111_195.0 / shape[0]                      # metres per pixel of the wanted grid
    out = []
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", AWS_NO_SIGN_REQUEST="YES", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2"):
        for name in names:
            with rasterio.open(item.assets[name].href) as src:
                x0, y0, x1, y1 = transform_bounds("EPSG:4326", src.crs, w, s, e, n, densify_pts=21)
                win = win_from_bounds(x0, y0, x1, y1, src.transform).round_offsets().round_lengths()
                win = win.intersection(Window(0, 0, src.width, src.height))
                shrink = max(1.0, want_m / abs(src.transform.a) * 0.9)
                hh, ww = max(2, int(win.height / shrink)), max(2, int(win.width / shrink))
                a = src.read(1, window=win, out_shape=(hh, ww), resampling=Resampling.nearest if name == "scl" else Resampling.average)
                wt = src.window_transform(win) * rasterio.Affine.scale(win.width / ww, win.height / hh)
                dst = np.zeros(shape, dtype=a.dtype)
                reproject(a, dst, src_transform=wt, src_crs=src.crs, dst_transform=tr, dst_crs="EPSG:4326",
                          resampling=Resampling.nearest if name == "scl" else Resampling.bilinear, src_nodata=0, dst_nodata=0)
            if name == "scl":
                out.append(dst.astype(np.uint8))
            else:
                r = (dst.astype(np.float32) + offset) / 10000.0
                r[dst == 0] = np.nan
                out.append(r)
    return out


def _cloud_share(scl) -> float:
    """Share of a scene-classification picture that is cloud, cloud shadow or missing (classes 0, 1, 3, 8, 9, 10)."""
    return float(np.isin(scl, (0, 1, 3, 8, 9, 10)).mean())


def true_colour(red, green, blue) -> np.ndarray:
    """Reflectance of the red, green and blue bands -> an 8-bit picture. Snow (very bright) keeps its detail."""
    rgb = np.stack([red, green, blue], axis=-1)
    rgb = np.clip(np.nan_to_num(rgb, nan=0.0) / 1.12, 0, 1) ** (1 / 1.9)
    return (rgb * 255).astype(np.uint8)


def sentinel_pair(bbox, event_day: str, res_m: float = 20.0, point=None, before_days: int = 60, after_days: int = 45,
                  max_cloud: float = 0.2, ids=None, dates=None, log=print) -> dict:
    """The clearest Sentinel-2 picture before an event and the first clear one after it.

    For every candidate the scene classification is read on a coarse grid around ``point`` (lat, lon; default: the
    middle of the box) and the cloudy share is measured there, because the cloud number of a whole 110-km tile says
    little about one valley. "Before" = the scene closest to the event with less than ``max_cloud`` cloud (else the
    clearest of the ``before_days``); "after" = the first such scene after the event.

    Returns ``{"before", "after": (ny, nx, 3) 8-bit true colour, "snow_before", "snow_after": share of the clear
    ground that is snow (NDSI > 0.4), "date_before", "date_after", "id_before", "id_after", "cloud_before",
    "cloud_after", "credit"}``. ``ids`` = (id of the scene before, id of the scene after) skips the search.
    ``dates`` = (day before, day after) as "YYYY-MM-DD" (either may be empty): the scene nearest to that day is taken
    (within five days of it; the clearest of them if none is clear).
    """
    from datetime import date, timedelta

    from pystac_client import Client

    s, n, w, e = bbox
    day = date.fromisoformat(str(event_day)[:10])
    pt = point or ((s + n) / 2, (w + e) / 2)
    small = box_around(pt[0], pt[1], 16, 16)
    cat = Client.open(STAC)

    def candidates(d0, d1):
        its = list(cat.search(collections=["sentinel-2-l2a"], intersects={"type": "Point", "coordinates": [pt[1], pt[0]]},
                              datetime=f"{d0.isoformat()}/{d1.isoformat()}", max_items=60).items())
        seen, out = set(), []
        for it in sorted(its, key=lambda i: i.datetime):
            k = (it.datetime.date(), it.properties.get("grid:code"))
            if k not in seen:
                seen.add(k)
                out.append(it)
        return out

    def choose(items, nearest_last: bool):
        scored = []
        for it in (items[::-1] if nearest_last else items):
            if it.properties.get("eo:cloud_cover", 0) > 92:
                continue
            try:
                scl, = _s2_read(it, ["scl"], small, (80, 80))
            except Exception:  # noqa: BLE001
                continue
            c = _cloud_share(scl)
            log(f"    {it.id}  {it.datetime.date()}  cloud near the point {c * 100:.0f}%")
            scored.append((c, it))
            if c <= max_cloud:
                return c, it
        if not scored:
            raise RuntimeError("no Sentinel-2 scene found for these dates")
        return min(scored, key=lambda x: x[0])

    def near(day_text):
        d = date.fromisoformat(str(day_text)[:10])
        its = sorted(candidates(d - timedelta(days=5), d + timedelta(days=5)), key=lambda i: abs((i.datetime.date() - d).days))
        return choose(its, False)

    if ids:                                                      # the two scenes are named: the same pictures on every run
        got = {it.id: it for it in cat.search(collections=["sentinel-2-l2a"], ids=list(ids)).items()}
        before, after = got[ids[0]], got[ids[1]]
        cb, ca = (_cloud_share(_s2_read(it, ["scl"], small, (80, 80))[0]) for it in (before, after))
        log(f"  Sentinel-2 scenes as named: {ids[0]} and {ids[1]}")
    else:
        log("  Sentinel-2 before the event:")
        cb, before = near(dates[0]) if dates and dates[0] else choose(candidates(day - timedelta(days=before_days), day - timedelta(days=1)), True)
        log("  Sentinel-2 after the event:")
        ca, after = near(dates[1]) if dates and dates[1] else choose(candidates(day + timedelta(days=1), day + timedelta(days=after_days)), False)
    ny = int(round((n - s) * 111_195.0 / res_m))
    nx = int(round((e - w) * 111_195.0 * np.cos(np.radians((s + n) / 2)) / res_m))
    out = {"credit": s2_credit([before.datetime.year, after.datetime.year])}
    for tag, it, c in (("before", before, cb), ("after", after, ca)):
        t0 = time.perf_counter()
        r, g, b = _s2_read(it, ["red", "green", "blue"], bbox, (ny, nx))
        g2, sw, scl = _s2_read(it, ["green", "swir16", "scl"], bbox, (ny // 2, nx // 2))
        clear = ~np.isin(scl, (0, 1, 3, 8, 9, 10)) & np.isfinite(g2) & np.isfinite(sw)
        ndsi = (g2 - sw) / np.maximum(g2 + sw, 1e-6)
        snow = clear & (ndsi > 0.4) & (g2 > 0.11)
        out[tag] = true_colour(r, g, b)
        out[f"snowmask_{tag}"] = np.where(clear, snow, False).astype(np.uint8) + (~clear).astype(np.uint8) * 2   # 0 none, 1 snow, 2 unseen
        out[f"snow_{tag}"] = float(snow.sum() / max(clear.sum(), 1))
        out[f"date_{tag}"], out[f"id_{tag}"], out[f"cloud_{tag}"] = it.datetime.date().isoformat(), it.id, float(c)
        log(f"  {tag}: {it.id}, {nx} x {ny} px of {res_m:g} m, snow on {out[f'snow_{tag}'] * 100:.0f}% of the clear ground "
            f"({time.perf_counter() - t0:.0f} s)")
    return out


# ---------------------------------------------------------------------------------------------------------- weather
def gfs(bbox, start: str, end: str, log=print) -> dict:
    """Hourly NOAA GFS analysis (0.25 degrees) for a box and a span of days, read from dynamical.org.

    Returns ``{"time": hours since 1970 (int64, UTC), "lat" (north first), "lon", "precip": mm per hour (the mean rate
    of the hour before), "t2m": degC at 2 m above the model's ground, "zs": height of the model's ground in metres
    (from its surface pressure with the standard atmosphere), "credit"}``. The store starts in May 2021.
    """
    import icechunk
    import xarray as xr

    s, n, w, e = bbox
    href = json.loads(_http(GFS_STAC, timeout=40).decode("utf-8"))["assets"]["icechunk-https"]["href"]
    store = icechunk.Repository.open(icechunk.http_storage(href)).readonly_session("main").store
    ds = xr.open_zarr(store, chunks=None, consolidated=False)
    first = str(ds["time"].values[0])[:10]
    if str(start)[:10] < first:
        raise ValueError(f"the GFS analysis store starts on {first}: choose a later date")
    sel = ds[list(GFS_VARS.values())].sel(time=slice(start, end), latitude=slice(n + 0.25, s - 0.25), longitude=slice(w - 0.25, e + 0.25))
    if sel.sizes["time"] == 0:
        raise ValueError(f"no GFS analysis between {start} and {end}")
    out = {}
    for short, name in GFS_VARS.items():
        t0 = time.perf_counter()
        for attempt in range(4):
            try:
                a = sel[name].load()
                break
            except Exception as err:  # noqa: BLE001
                if attempt == 3:
                    raise
                log(f"    retry {attempt + 1} after {type(err).__name__}")
                time.sleep(5 * (attempt + 1))
        out[short] = a.values.astype(np.float32)
        log(f"  weather: {name} {a.shape} ({time.perf_counter() - t0:.0f} s)")
    out["precip"] = np.nan_to_num(out["precip"] * 3600.0, nan=0.0)                 # kg m-2 s-1 -> mm per hour
    ps = np.nanmean(out.pop("ps"), axis=0)
    out["zs"] = (44330.77 * (1.0 - (ps / 101325.0) ** 0.190263)).astype(np.float32)  # pressure -> height, standard atmosphere
    out["time"] = (sel["time"].values.astype("datetime64[h]").astype(np.int64))
    out["lat"], out["lon"] = sel["latitude"].values.copy(), sel["longitude"].values.copy()
    out["credit"] = GFS_CREDIT
    return out


# ------------------------------------------------------------------------------------------------------------- names
def osm_points(bbox, log=print) -> list[dict]:
    """Named peaks, villages, camps and passes of a box from OpenStreetMap: ``[{"kind", "name", "lat", "lon", "ele"}]``."""
    s, n, w, e = bbox
    b = f"({s:.4f},{w:.4f},{n:.4f},{e:.4f})"
    q = (f'[out:json][timeout:90];(node["natural"="peak"]["name"]{b};node["place"~"village|hamlet|town"]{b};'
         f'node["tourism"="camp_site"]["name"]{b};node["natural"="saddle"]["name"]{b};'
         f'way["natural"="glacier"]["name"]{b};);out center tags;')
    body = urllib.parse.urlencode({"data": q}).encode("ascii")
    err = None
    for url in OVERPASS:
        for attempt in range(2):
            try:
                rows = json.loads(_http(url, data=body, timeout=120).decode("utf-8"))["elements"]
                out = []
                for r in rows:
                    t = r.get("tags", {})
                    name = t.get("name:en") or t.get("int_name") or t.get("name") or ""
                    if not name or not name.isascii():
                        continue
                    kind = ("peak" if t.get("natural") == "peak" else "pass" if t.get("natural") == "saddle" else
                            "glacier" if t.get("natural") == "glacier" else "camp" if t.get("tourism") == "camp_site" else "place")
                    try:
                        ele = float(str(t.get("ele", "")).replace("m", "").strip())
                    except ValueError:
                        ele = float("nan")
                    out.append({"kind": kind, "name": name, "lat": float(r.get("lat", r.get("center", {}).get("lat"))),
                                "lon": float(r.get("lon", r.get("center", {}).get("lon"))), "ele": ele})
                log(f"  names: {len(out)} named peaks, places and camps from OpenStreetMap")
                return out
            except Exception as e2:  # noqa: BLE001
                err = e2
                time.sleep(4)
    raise RuntimeError(f"the Overpass API did not answer ({type(err).__name__})")


# -------------------------------------------------------------------------------------------- cache, live, shipped
def bundle_path(key: str) -> Path | None:
    """The shipped reduced inputs of a preset (``data/avalanche/<key>.npz``), or None."""
    try:
        return _data.path(GROUP, f"{key}.npz", log=lambda *_: None)
    except (FileNotFoundError, OSError):
        return None


def get(piece: str, key: str, live, log=print, source: str = "auto") -> dict:
    """One input, in this order: the work folder, a live read (kept in the work folder), the shipped copy of a preset.

    piece   "dem", "region", "s2", "gfs", "osm"
    key     the name of the place and settings: it is the folder name in the work folder
    live    a function without arguments that reads the piece from its public source
    source  "auto" (the order above), "live" (never the shipped copy), "shipped" (only the shipped copy)
    """
    p = work(key) / f"{piece}.npz"
    if source != "shipped":
        if p.exists():
            return _load(p)
        lock = p.with_name(p.name + ".lock")
        if not _take(lock, p, log):                              # another process has just made it
            return _load(p)
        last_err = None
        try:
            tries = 1 if bundle_path(key.split("__")[0]) is not None else 3   # no shipped copy: try the public source again
            for i in range(tries):
                try:
                    d = live()
                    break
                except Exception as err:  # noqa: BLE001
                    last_err = err
                    if i == tries - 1:
                        raise
                    log(f"  live read of '{piece}' failed ({type(err).__name__}); trying again in {5 * (i + 1)} s")
                    time.sleep(5 * (i + 1))
            if "coarse" in d and bundle_path(key.split("__")[0]) is not None:
                raise RuntimeError("only the coarse fallback could be read")
            d = {k: (np.asarray(v) if not isinstance(v, (str, list, dict)) else np.asarray(json.dumps(v) if not isinstance(v, str) else v))
                 for k, v in d.items()}
            if "coarse" in d:                                    # a fallback is used, but not kept: the next run tries again
                return d
            _save(p, **d)
            return _load(p)
        except Exception as err:  # noqa: BLE001
            if source == "live":
                raise
            last_err = err
            log(f"  live read of '{piece}' failed ({type(err).__name__}: {str(err)[:160]})")
        finally:
            try:
                lock.unlink()
            except OSError:
                pass
    b = bundle_path(key.split("__")[0])
    if b is None:
        why = f" (last error: {type(last_err).__name__}: {str(last_err)[:160]})" if source != "shipped" and last_err else ""
        raise RuntimeError(f"'{piece}' could not be read and no shipped copy exists for {key!r}{why}")
    d = _load(b)
    got = {k[len(piece) + 1:]: v for k, v in d.items() if k.startswith(piece + "_")}
    if not got:
        raise RuntimeError(f"the shipped copy has no '{piece}'")
    log(f"  -> '{piece}' from the shipped copy {b.name}")
    return got


def text(v) -> str:
    """A string stored in an ``.npz`` file back as a string."""
    return str(v.item() if hasattr(v, "item") and getattr(v, "ndim", 1) == 0 else v)
