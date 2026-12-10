"""gismaps.floodchange.s2: a flood seen by Sentinel-2 (optical): true colour, false colour and a water index.

Sentinel-2 photographs the ground in 13 colours (bands) every 5 days. Water is dark in the near and short-wave
infrared, so a ratio of the green band and the short-wave infrared band separates it well from land:

    MNDWI = (green - SWIR1) / (green + SWIR1)          modified normalised difference water index (Xu 2006),
                                                       bands B03 and B11; water where MNDWI > 0
    NDWI  = (green - NIR) / (green + NIR)              normalised difference water index (McFeeters 1996),
                                                       bands B03 and B08; water where NDWI > 0

The steps (``prepare`` + ``detect``):

1. **Scenes**      the Level-2A scenes (surface reflectance) over the box in each date window, from the Microsoft
                   Planetary Computer, no key
2. **Clear sky**   per date, the share of the box that the scene classification (SCL) calls clear; the clearest date
                   of each window is used (several tiles of the same day are joined)
3. **Cloud mask**  SCL classes kept as clear: 2 dark area, 4 vegetation, 5 bare soil, 6 water, 7 unclassified,
                   11 snow; dropped: 0 no data, 1 saturated, 3 cloud shadow, 8 and 9 cloud, 10 thin cirrus
4. **Reflectance** digital numbers / 10 000, after removing the offset of 1000 that scenes of processing baseline
                   04.00 and later (from 25 January 2022) carry
5. **Water**       MNDWI (or NDWI) above a threshold on each date
6. **Flood**       water after the event that was not water before, not permanent water (JRC Global Surface Water,
                   water in at least 10 months of the year), seen clear on both dates; groups of fewer than
                   ``min_cells`` cells dropped

Clouds are the limit: during a flood the sky is often covered, so the first clear picture after the peak may show a
flood already going down. Radar (``method="s1"``) sees through cloud.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
UA = "gismaps-tutorials/0.1"
COLLECTION = "sentinel-2-l2a"
CLEAR_SCL = (2, 4, 5, 6, 7, 11)
BANDS = ("B02", "B03", "B04", "B08", "B11", "B12")
GDAL_ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_USERAGENT=UA, GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2",
                CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.tiff,.TIF")
CREDIT = "Contains modified Copernicus Sentinel data {years} (Sentinel-2 Level-2A, Microsoft Planetary Computer)"


def cache_dir(cache=None) -> Path:
    p = Path(cache) if cache else Path("gismaps_cache") / "floodchange"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _key(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _client():
    import pystac_client

    return pystac_client.Client.open(STAC, headers={"User-Agent": UA})


def _sign(item):
    import planetary_computer as pc

    return pc.sign(item)


def search(box, start: str, end: str, max_cloud: float = 90.0, log=print) -> list[dict]:
    """The Sentinel-2 L2A dates over ``box`` in a window: [dict(date, items, cloud (mean scene cloud %))], oldest first."""
    items = list(_client().search(collections=[COLLECTION], bbox=list(box), datetime=f"{start}/{end}", query={"eo:cloud_cover": {"lt": max_cloud}},
                                  max_items=400).items())
    days = {}
    for it in items:
        d = str(it.datetime)[:10]
        days.setdefault(d, []).append(it)
    out = [dict(date=d, items=v, cloud=float(np.mean([i.properties.get("eo:cloud_cover", 100) for i in v]))) for d, v in sorted(days.items())]
    log(f"  Sentinel-2 {start} to {end}: {len(out)} dates with scenes under {max_cloud:g} % cloud")
    return out


def _read_onto(href: str, g: dict, resampling: str = "average") -> np.ndarray:
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.vrt import WarpedVRT

    ny, nx = g["shape"]
    with rasterio.open(href) as ds:
        res = abs(ds.res[0])
        level = None
        for k, f in enumerate(ds.overviews(1)):
            if res * f <= g["cell_m"] * 0.75:
                level = k
    with rasterio.open(href, **({} if level is None else {"overview_level": level})) as ds:
        with WarpedVRT(ds, crs="EPSG:4326", transform=g["transform"], width=nx, height=ny, resampling=getattr(Resampling, resampling), src_nodata=0,
                       nodata=0) as v:
            a = v.read(1).astype("float32")
    a[a == 0] = np.nan
    return a


def _offset(item) -> float:
    pb = str(item.properties.get("s2:processing_baseline", "0"))
    try:
        return -1000.0 if float(pb) >= 4.0 else 0.0
    except ValueError:
        return 0.0


def read_date(day: dict, g: dict, bands=BANDS, cache=None, log=print) -> dict:
    """One date on the grid: reflectance of each band (0..1, NaN = none) and the SCL classes. Cached."""
    import rasterio

    f = cache_dir(cache) / f"s2_{day['date']}_{_key([round(v, 6) for v in g['box']], g['shape'], g['cell_m'], list(bands))}.npz"
    if f.exists():
        z = np.load(f)
        return {k: z[k] for k in z.files}
    out = {b: np.full(g["shape"], np.nan, "float32") for b in bands}
    out["SCL"] = np.full(g["shape"], np.nan, "float32")
    with rasterio.Env(**GDAL_ENV):
        for it in day["items"]:
            s = _sign(it)
            off = _offset(it)
            scl = _read_onto(s.assets["SCL"].href, g, "nearest")
            out["SCL"] = np.where(np.isfinite(out["SCL"]), out["SCL"], scl)
            for b in bands:
                a = _read_onto(s.assets[b].href, g, "average")
                a = (a + off) / 10000.0
                out[b] = np.where(np.isfinite(out[b]), out[b], a)
    log(f"  read Sentinel-2 {day['date']} ({len(day['items'])} tile{'s' if len(day['items']) != 1 else ''})")
    np.savez_compressed(f, **out)
    return out


def clear_share(day: dict, g: dict, cache=None) -> float:
    """Share of the grid the scene classification calls clear on that date (read on a coarse copy of the grid)."""
    import rasterio
    from rasterio.transform import from_origin

    ny, nx = g["shape"]
    k = max(1, int(np.ceil(max(ny, nx) / 200)))
    gc = dict(g, shape=(int(np.ceil(ny / k)), int(np.ceil(nx / k))), cell_m=g["cell_m"] * k, transform=from_origin(g["box"][0], g["box"][3], g["dx"] * k, g["dy"] * k))
    f = cache_dir(cache) / f"s2scl_{day['date']}_{_key([round(v, 6) for v in g['box']], gc['shape'])}.npy"
    if f.exists():
        scl = np.load(f)
    else:
        scl = np.full(gc["shape"], np.nan, "float32")
        with rasterio.Env(**GDAL_ENV):
            for it in day["items"]:
                a = _read_onto(_sign(it).assets["SCL"].href, gc, "nearest")
                scl = np.where(np.isfinite(scl), scl, a)
        np.save(f, scl)
    return float(np.isin(scl, CLEAR_SCL).mean())


def best_date(days: list[dict], g: dict, prefer: str = "clear", cache=None, log=print) -> dict:
    """The date of a window with the most clear sky over the map (``prefer="first"``: the first date at least 70 % clear)."""
    if not days:
        raise ValueError("no Sentinel-2 picture in this window: widen the dates")
    scored = []
    for d in days:
        c = clear_share(d, g, cache)
        scored.append((c, d))
        log(f"    {d['date']}: {100 * c:.0f} % clear")
        if prefer == "first" and c >= 0.7:
            return dict(d, clear=c)
    c, d = max(scored, key=lambda t: t[0])
    return dict(d, clear=c)


def index(r: dict, which: str = "mndwi") -> np.ndarray:
    """MNDWI (green vs SWIR1, Xu 2006) or NDWI (green vs NIR, McFeeters 1996)."""
    g = r["B03"]
    other = r["B11"] if which == "mndwi" else r["B08"]
    with np.errstate(all="ignore"):
        return (g - other) / (g + other)


def clear(r: dict) -> np.ndarray:
    return np.isin(r["SCL"], CLEAR_SCL)


def detect(before: dict, after: dict, permanent=None, which: str = "mndwi", threshold: float = 0.0, min_cells: int = 8) -> dict:
    """Water on each date and the new water (flood). Returns dict(flood, water_before, water_after, seen, kept)."""
    from ..sar import radar

    ib, ia = index(before, which), index(after, which)
    seen = clear(before) & clear(after) & np.isfinite(ib) & np.isfinite(ia)
    with np.errstate(invalid="ignore"):
        wb = seen & (ib > threshold)
        wa = seen & (ia > threshold)
    perm = np.zeros(wa.shape, bool) if permanent is None else np.asarray(permanent, bool)
    kept = dict(seen=int(seen.sum()), water_after=int(wa.sum()))
    cand = wa & ~wb
    kept["new_water"] = int(cand.sum())
    cand &= ~perm
    kept["not_permanent"] = int(cand.sum())
    flood = radar.sieve(cand, int(min_cells))
    kept["sieve"] = int(flood.sum())
    return dict(flood=flood, water_before=wb & ~perm, water_after=wa, seen=seen, index_before=ib, index_after=ia, kept=kept)


def ndvi(r: dict) -> np.ndarray:
    """Normalised difference vegetation index (NIR B08, red B04): green plants high, bare ground and mud low."""
    with np.errstate(all="ignore"):
        return (r["B08"] - r["B04"]) / (r["B08"] + r["B04"])


def bsi(r: dict) -> np.ndarray:
    """Bare soil index (Rikimaru et al. 2002): ((SWIR1 + red) - (NIR + blue)) / ((SWIR1 + red) + (NIR + blue))."""
    a, b = r["B11"] + r["B04"], r["B08"] + r["B02"]
    with np.errstate(all="ignore"):
        return (a - b) / (a + b)


def detect_mud(before: dict, after: dict, permanent=None, d_ndvi: float = -0.08, d_bsi: float = 0.04, min_cells: int = 8, which: str = "mndwi") -> dict:
    """Ground the flood scoured or buried in mud: cells seen clear on both dates whose plants were lost (NDVI fell by
    more than ``-d_ndvi``) AND that became barer (bare soil index rose by more than ``d_bsi``), not water before.
    Flash floods in dry valleys (a wadi) leave little standing water but a wide scar of mud and debris: this is what
    an optical picture can measure there. Returns the same keys as ``detect`` (``flood`` = the scar)."""
    from ..sar import radar

    ib, ia = index(before, which), index(after, which)
    seen = clear(before) & clear(after) & np.isfinite(ib) & np.isfinite(ia)
    with np.errstate(invalid="ignore"):
        wb = seen & (ib > 0)
        wa = seen & (ia > 0)
        dn = ndvi(after) - ndvi(before)
        db = bsi(after) - bsi(before)
        cand = seen & (dn < d_ndvi) & (db > d_bsi) & ~wb
    perm = np.zeros(wa.shape, bool) if permanent is None else np.asarray(permanent, bool)
    kept = dict(seen=int(seen.sum()), candidates=int(cand.sum()))
    cand &= ~perm
    flood = radar.sieve(cand, int(min_cells))
    kept["sieve"] = int(flood.sum())
    return dict(flood=flood, water_before=wb & ~perm, water_after=wa, seen=seen, index_before=ib, index_after=ia, kept=kept)


def stretch(ref: list[dict], bands=("B04", "B03", "B02"), lo: float = 2.0, hi: float = 98.0, gamma: float = 1.15):
    """One colour stretch for several dates (so before and after look alike): the 2nd and 98th percentile of all clear
    cells of each band. Returns a function r -> float RGB picture."""
    lims = []
    for b in bands:
        vals = np.concatenate([r[b][clear(r) & np.isfinite(r[b])].ravel() for r in ref])
        vals = vals if vals.size else np.array([0.0, 0.3])
        lims.append((float(np.percentile(vals, lo)), float(np.percentile(vals, hi))))

    def apply(r: dict, unseen="#bdbdbd") -> np.ndarray:
        from ..look import themes as T

        rgb = np.stack([np.clip((r[b] - a) / max(z - a, 1e-6), 0, 1) for b, (a, z) in zip(bands, lims)], -1) ** (1 / gamma)
        rgb = np.nan_to_num(rgb, nan=0.0).astype("float32")
        bad = ~np.isfinite(r[bands[0]])
        rgb[bad] = T.rgb(unseen)
        return rgb

    return apply
