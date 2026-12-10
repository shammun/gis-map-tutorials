"""gismaps.sar.s1: read Sentinel-1 radar pictures and their helper layers with no key and no account.

The route (all anonymous, read as small windows straight from cloud files):

* **Sentinel-1 RTC** on the Microsoft Planetary Computer (collection ``sentinel-1-rtc``): the Ground Range Detected
  scenes of Sentinel-1, already calibrated and terrain-corrected to *gamma nought* (the share of the radar pulse that
  comes back, as linear power), 10 m cells, with overviews. Found through its STAC catalogue; each file address is
  signed by the free ``planetary-computer`` package (no account).
* **JRC Global Surface Water** v1.4 (Pekel et al. 2016), collection ``jrc-gsw``: where water was seen in 1984-2021
  (``occurrence`` in per cent of the time, ``seasonality`` in months of the year): the permanent-water mask.
* **Copernicus DEM GLO-30**, collection ``cop-dem-glo-30``: heights for the slope and height-above-water masks.

``grid``          the map grid of a box (latitude-longitude, cells square on the ground)
``search``        the scenes over a box between two dates
``passes``        scenes grouped into satellite passes (date + relative orbit), with the share of the box each covers
``read_pass``     one pass as an array on the grid (linear power), cached
``composite``     the median of several passes
``surface_water`` / ``elevation``   the helper layers on the same grid

Credits these data ask for: "Contains modified Copernicus Sentinel data <year>" (processed to RTC by Catalyst and
Microsoft); "Source: EC JRC/Google" for Global Surface Water; "© DLR e.V. 2010-2014 and © Airbus Defence and Space
GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA" for the Copernicus DEM.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
S1_COLLECTION = "sentinel-1-rtc"
UA = "gismaps-tutorials/0.1"
KM_LAT = 110.574
GDAL_ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_USERAGENT=UA, GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2",
                GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES", VSI_CACHE="TRUE", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.tiff")

S1_CREDIT = "Contains modified Copernicus Sentinel data {years}, terrain-corrected (RTC) on the Microsoft Planetary Computer"
GSW_CREDIT = "Permanent water: JRC Global Surface Water v1.4, source EC JRC/Google (Pekel et al. 2016)"
DEM_CREDIT = "Heights: Copernicus DEM GLO-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA"


def km_lon(lat: float) -> float:
    return 111.320 * math.cos(math.radians(lat))


def cache_dir(cache=None) -> Path:
    p = Path(cache) if cache else Path("gismaps_cache") / "sar"
    p.mkdir(parents=True, exist_ok=True)
    return p


# ------------------------------------------------------------------------------------------------------------ the grid
def grid(box, max_cells: float = 1.6e6, cell_m: float | None = None) -> dict:
    """The grid of a map box ``(west, south, east, north)``: cells that are square on the ground.

    ``cell_m`` is chosen so that the grid has at most ``max_cells`` cells, never finer than 20 m (the detail a
    Sentinel-1 GRD picture really holds). Returns dict(box, lon, lat (cell centres, north first), shape, cell_m,
    transform (affine, for rasterio), km2 (area of one cell))."""
    from rasterio.transform import from_origin

    w, s, e, n = (float(v) for v in box)
    lat0 = 0.5 * (s + n)
    wk, hk = (e - w) * km_lon(lat0), (n - s) * KM_LAT
    if cell_m is None:
        cell_m = max(20.0, math.sqrt(wk * hk * 1e6 / max_cells))
        cell_m = float(next((c for c in (20, 30, 40, 50, 60, 80, 100, 120, 150, 200, 250, 300, 400, 500, 750, 1000) if c >= cell_m), math.ceil(cell_m / 500) * 500))
    dx, dy = cell_m / 1000 / km_lon(lat0), cell_m / 1000 / KM_LAT
    nx, ny = max(8, int(round((e - w) / dx))), max(8, int(round((n - s) / dy)))
    return dict(box=(w, n - ny * dy, w + nx * dx, n), lon=w + (np.arange(nx) + 0.5) * dx, lat=n - (np.arange(ny) + 0.5) * dy,
                shape=(ny, nx), cell_m=cell_m, dx=dx, dy=dy, transform=from_origin(w, n, dx, dy), km2=(cell_m / 1000) ** 2)


def _key(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _grid_key(g: dict):
    return [round(v, 6) for v in g["box"]], g["shape"], g["cell_m"]


# ---------------------------------------------------------------------------------------------------------- the scenes
def _client():
    try:
        import pystac_client
    except ImportError as e:  # pragma: no cover
        raise ImportError('the no-key Sentinel-1 route needs: pip install pystac-client planetary-computer rasterio') from e
    return pystac_client.Client.open(STAC, headers={"User-Agent": UA})


def search(box, start: str, end: str, collection: str = S1_COLLECTION, log=print) -> list[dict]:
    """The Sentinel-1 scenes that touch ``box`` between ``start`` and ``end`` ("YYYY-MM-DD"), oldest first.

    Each scene: dict(id, time, date, orbit ("ascending"/"descending"), track (relative orbit number), platform,
    shape (footprint, shapely), pols, item)."""
    import shapely.geometry as sg

    out = []
    for attempt in range(3):
        try:
            items = list(_client().search(collections=[collection], bbox=list(box), datetime=f"{start}/{end}", max_items=2000).items())
            break
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                raise RuntimeError(f"the scene catalogue did not answer ({type(e).__name__}: {str(e)[:120]}); try again in a minute") from e
    for it in items:
        p = it.properties
        if p.get("sar:instrument_mode", "IW") != "IW":
            continue
        out.append(dict(id=it.id, time=str(p["datetime"]), date=str(p["datetime"])[:10], orbit=p.get("sat:orbit_state", ""), track=int(p.get("sat:relative_orbit", 0)),
                        platform=p.get("platform", ""), shape=sg.shape(it.geometry).buffer(0), pols=[k.upper() for k in it.assets if k in ("vv", "vh", "hh", "hv")], item=it))
    out.sort(key=lambda s: s["time"])
    return out


def passes(scenes: list[dict], box) -> list[dict]:
    """Scenes of the same day and track are one pass of the satellite (it cuts its strip into ~25 s scenes).

    Returns the passes, oldest first: dict(date, time, orbit, track, platform, scenes, cover) where ``cover`` is the
    share of the box that the pass saw (0 to 1)."""
    import shapely
    import shapely.ops

    frame = shapely.box(*box)
    groups: dict = {}
    for s in scenes:
        groups.setdefault((s["date"], s["track"], s["orbit"]), []).append(s)
    out = []
    for (date, track, orbit), ss in groups.items():
        u = shapely.ops.unary_union([s["shape"] for s in ss]).intersection(frame)
        out.append(dict(date=date, time=ss[0]["time"], orbit=orbit, track=track, platform=ss[0]["platform"], scenes=ss, cover=float(u.area / frame.area),
                        pols=sorted(set.intersection(*(set(s["pols"]) for s in ss)))))
    out.sort(key=lambda p: p["time"])
    return out


def table(ps: list[dict]) -> str:
    """Passes as a small text table (for a notebook)."""
    rows = ["date        time(UTC)  orbit       track  satellite     scenes  covers"]
    for p in ps:
        rows.append(f"{p['date']}  {p['time'][11:16]}      {p['orbit']:<10}  {p['track']:>5}  {p['platform']:<12}  {len(p['scenes']):>6}  {100 * p['cover']:5.0f} %")
    return "\n".join(rows)


def choose_track(before: list[dict], after: list[dict], min_cover: float = 0.6) -> dict:
    """The viewing geometry to use for a before/after pair.

    A radar looks sideways; the same field looks different from an ascending pass (evening, looking east) and a
    descending pass (morning, looking west), and from tracks with different viewing angles. A before/after
    comparison is only fair when both pictures come from the *same track* (same orbit direction, same angle).
    The track chosen is the one that has passes both before and after and covers most of the box after the event;
    of equally good ones the track whose after-pass is earliest.

    Returns dict(track, orbit, cover, before=[passes], after=[passes]); raises ValueError when no track has both."""
    best = None
    for tr in sorted({(p["track"], p["orbit"]) for p in after}):
        a = [p for p in after if (p["track"], p["orbit"]) == tr]
        b = [p for p in before if (p["track"], p["orbit"]) == tr]
        if not a or not b:
            continue
        cover = min(max(p["cover"] for p in a), max(p["cover"] for p in b))
        # enough of the box first, then more of it (in steps of 10 %), then the earliest picture after the event
        cand = dict(track=tr[0], orbit=tr[1], cover=cover, before=b, after=a,
                    score=(cover >= min_cover, round(min(cover, 0.95), 1), [-int(x) for x in a[0]["date"].split("-")]))
        if best is None or cand["score"] > best["score"]:
            best = cand
    if best is None:
        raise ValueError("no Sentinel-1 track has pictures both before and after: widen the before or the after dates")
    best.pop("score")
    return best


def _sign(item):
    import planetary_computer as pc

    return pc.sign(item)


def _read_onto(href: str, g: dict, resampling: str = "average", band: int = 1, nodata=None) -> np.ndarray:
    """One cloud GeoTIFF warped onto the grid (float32, NaN where it has no data).

    Cloud GeoTIFFs carry ready-made smaller copies of themselves (overviews, each half the size of the one before).
    The copy just finer than the grid is read, so a 120 m map of a 10 m file moves about a hundredth of the bytes."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.vrt import WarpedVRT

    ny, nx = g["shape"]
    with rasterio.open(href) as ds:
        res = abs(ds.res[0]) * (111320.0 if ds.crs and ds.crs.is_geographic else 1.0)        # cell size in metres
        level = None
        for k, f in enumerate(ds.overviews(band)):
            if res * f <= g["cell_m"] * 0.75:
                level = k
    with rasterio.open(href, **({} if level is None else {"overview_level": level})) as ds:
        nd = ds.nodata if nodata is None else nodata
        is_float = ds.dtypes[0].startswith("float")
        with WarpedVRT(ds, crs="EPSG:4326", transform=g["transform"], width=nx, height=ny, resampling=getattr(Resampling, resampling),
                       src_nodata=nd, nodata=np.nan if is_float else nd) as v:
            a = v.read(band).astype("float32")
    if nd is not None and not (isinstance(nd, float) and math.isnan(nd)):
        a[a == nd] = np.nan
    return a


def read_pass(p: dict, g: dict, pol: str = "VV", cache=None, log=print) -> np.ndarray:
    """One pass on the grid, as linear power (gamma nought); NaN outside the strip. Cached as a small file.

    Each grid cell is the *mean power* of the 10 m cells inside it (``average`` resampling of linear power, which is
    what radar people call multilooking: it already calms speckle)."""
    import rasterio

    pol = pol.upper()
    f = cache_dir(cache) / f"s1_{p['date']}_{p['track']}_{pol}_{_key(_grid_key(g))}.npy"
    if f.exists():
        return np.load(f)
    out = np.full(g["shape"], np.nan, "float32")
    with rasterio.Env(**GDAL_ENV):
        for s in p["scenes"]:
            if pol.lower() not in s["item"].assets:
                raise ValueError(f"scene {s['id']} has no {pol} channel (it has {', '.join(s['pols'])})")
            a = None
            for attempt in range(3):
                try:
                    a = _read_onto(_sign(s["item"]).assets[pol.lower()].href, g, "average", nodata=-32768.0)
                    break
                except Exception as e:  # noqa: BLE001
                    if attempt == 2:
                        raise RuntimeError(f"could not read {s['id']} ({type(e).__name__}: {str(e)[:120]})") from e
            a[~(a > 0)] = np.nan
            out = np.where(np.isfinite(out), out, a)
    log(f"  read {p['date']} track {p['track']} {pol}: {100 * np.isfinite(out).mean():.0f} % of the grid")
    np.save(f, out)
    return out


def composite(ps: list[dict], g: dict, pol: str = "VV", how: str = "median", cache=None, log=print) -> np.ndarray:
    """Several passes as one picture: the median (or mean) power of each cell. The median of a few dates removes
    one-off things (a ship, a rain cell, a field that happened to be wet) and lowers speckle further."""
    stack = np.stack([read_pass(p, g, pol, cache, log) for p in ps])
    with np.errstate(all="ignore"):
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return (np.nanmedian(stack, 0) if how == "median" else np.nanmean(stack, 0)).astype("float32")


# ------------------------------------------------------------------------------------------------------- helper layers
def _layer(collection: str, asset: str, g: dict, resampling: str, cache, tag: str, log) -> np.ndarray:
    import rasterio

    f = cache_dir(cache) / f"{tag}_{_key(_grid_key(g))}.npy"
    if f.exists():
        return np.load(f)
    w, s, e, n = g["box"]
    items = list(_client().search(collections=[collection], bbox=[w, s, e, n]).items())
    if not items:
        raise RuntimeError(f"no {collection} tile over this box")
    out = np.full(g["shape"], np.nan, "float32")
    with rasterio.Env(**GDAL_ENV):
        for it in items:
            a = _read_onto(_sign(it).assets[asset].href, g, resampling)
            out = np.where(np.isfinite(out), out, a)
    np.save(f, out)
    log(f"  read {tag} ({len(items)} tile{'s' if len(items) != 1 else ''})")
    return out


def surface_water(g: dict, what: str = "seasonality", cache=None, log=print) -> np.ndarray:
    """JRC Global Surface Water on the grid. ``what`` = "seasonality" (months of the year with water, 0-12, in
    2021) or "occurrence" (per cent of all observations 1984-2021 with water, 0-100). 255 (no data) -> NaN."""
    a = _layer("jrc-gsw", what, g, "nearest" if g["cell_m"] <= 40 else "average", cache, f"gsw_{what}", log)
    a[a > (12.5 if what == "seasonality" else 100.5)] = np.nan
    return a


def elevation(g: dict, cache=None, log=print) -> np.ndarray:
    """Copernicus DEM (30 m; the 90 m version for coarse grids) on the grid, metres above the geoid."""
    return _layer("cop-dem-glo-90" if g["cell_m"] >= 90 else "cop-dem-glo-30", "data", g, "average", cache, "dem", log)
