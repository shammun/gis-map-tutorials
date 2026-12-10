"""gismaps.sar.flooding: from two radar pictures to a flood map, one step at a time.

The method is the change-detection recipe that the UN-SPIDER recommended practice made widely used (a picture from
before the flood, one from after, same viewing geometry; water that is new shows as a strong drop of backscatter),
combined with a threshold on the picture after the flood, and cleaned with the usual masks:

1. **Orbit selection**   before and after from the same track (same direction, same viewing angle): ``s1.choose_track``
2. **Reference picture** the median of several passes before the event: ``s1.composite``
3. **Speckle filter**    Lee filter on linear power: ``radar.speckle``
4. **Decibels**          ``radar.to_db``
5. **Open water after**  cells darker than a threshold found from the picture itself (split-based Otsu)
6. **Change**            cells that became at least ``change_db`` darker (the log-ratio of after and before)
7. **Masks**             permanent water (JRC Global Surface Water), steep slopes (radar shadow), cells far above
                         the nearest permanent water
8. **Minimum mapping unit**  groups of fewer than ``min_cells`` touching cells are dropped: ``radar.sieve``

``detect`` does steps 5-8 on arrays and reports how many cells each step kept; ``prepare`` does 1-4 for a place and
two date windows by the no-key route; ``areas`` counts square kilometres, in total and per district.

What a radar flood map cannot see: water under dense trees or between buildings (the pulse bounces twice and comes
back bright), floods that came and went between two passes (Sentinel-1 returns every 6 to 12 days), and it can
mistake very smooth dry ground (sand, tarmac, dry lake beds) or wet snow for water. Flooded rice paddies and
shrimp ponds are water to the radar; whether they are "flood" depends on what was there before.
"""
from __future__ import annotations

import numpy as np

from . import radar
from . import s1

#: sensible limits of the open-water threshold in dB, and the value used when the picture has no two humps
T_LIMITS = {"VV": (-21.0, -14.0, -17.0), "VH": (-28.0, -20.0, -24.0)}
METHODS = ("both", "change", "threshold")
STEPS = ("orbit", "reference", "speckle", "decibels", "open_water", "change", "masks", "sieve")


def threshold_for(after_db, pol: str = "VV", threshold="auto", log=print) -> dict:
    """The open-water threshold of a picture in dB: a number you give, or "auto" = split-based Otsu, kept inside
    sensible limits. Returns dict(threshold, how, tiles_used, ashman_d)."""
    lo, hi, default = T_LIMITS[pol.upper()]
    if threshold not in (None, "auto", ""):
        t = float(threshold)
        if not -35 <= t <= -5:
            raise ValueError(f"threshold_db must be between -35 and -5 dB, or \"auto\" (got {t:g})")
        return dict(threshold=t, how="given", tiles_used=0, ashman_d=radar.bimodality(after_db, t)["ashman_d"])
    tile = max(40, min(200, min(after_db.shape) // 6))
    sp = radar.split_threshold(after_db, tile=tile)
    if sp["threshold"] is not None and sp["tiles_used"] >= 3:
        t, how = sp["threshold"], f"split-based Otsu, median of {sp['tiles_used']} two-humped tiles of {sp['tiles_tried']}"
    else:
        try:
            t = radar.otsu(after_db)
            how = "Otsu on the whole picture (too few two-humped tiles)"
        except ValueError:
            t, how = default, "default (no valid cells)"
        if radar.bimodality(after_db, t)["ashman_d"] < 1.5:
            t, how = default, f"default {default:g} dB (the picture has no clear water hump)"
    if not lo <= t <= hi:
        how += f"; moved into the limits {lo:g} to {hi:g} dB from {t:.1f}"
        t = float(np.clip(t, lo, hi))
    return dict(threshold=float(t), how=how, tiles_used=sp["tiles_used"], ashman_d=radar.bimodality(after_db, t)["ashman_d"])


def detect(before_db, after_db, permanent=None, slope=None, height=None, pol: str = "VV", method: str = "both", change_db: float = -3.0,
           threshold="auto", max_slope: float = 5.0, max_height: float | None = 20.0, min_cells: int = 8, log=print) -> dict:
    """Steps 5 to 8: the flood mask of one date.

    Parameters
    ----------
    before_db, after_db : 2-D arrays in decibels (already speckle-filtered); NaN = not seen
    permanent : bool array, True where water is there in normal times (never counted as flood)
    slope : degrees; cells steeper than ``max_slope`` are masked
    height : metres above the nearest permanent water; cells higher than ``max_height`` are masked (None = no such mask)
    method : "both" (dark after AND much darker than before), "change" (much darker than before only),
             "threshold" (dark after only: counts every water body that is not permanent water)
    change_db : the drop that counts as change, in dB (-3 dB = the cell sends back half the power it did)
    threshold : "auto" or a number in dB
    min_cells : minimum mapping unit in cells

    Returns
    -------
    dict
        ``flood`` (bool), ``water_after`` (dark after), ``water_before`` (dark before and not permanent: water that
        was already there), ``seen`` (cells with data on both dates), ``masked`` (dropped by slope/height),
        ``threshold``, ``threshold_how``, ``kept`` (cells left after each step, for the notebook).
    """
    if method not in METHODS:
        raise ValueError(f"method must be one of {', '.join(METHODS)} (got {method!r})")
    if not -12 <= float(change_db) <= -0.5:
        raise ValueError(f"change_db must be between -12 and -0.5 dB (got {change_db})")
    b, a = np.asarray(before_db, "float32"), np.asarray(after_db, "float32")
    seen = np.isfinite(a) & np.isfinite(b)
    th = threshold_for(np.where(seen, a, np.nan), pol, threshold, log)
    t = th["threshold"]
    with np.errstate(invalid="ignore"):
        dark_after = seen & (a < t)
        dark_before = seen & (b < t)
        dropped = seen & ((a - b) < float(change_db))
    cand = dark_after & dropped if method == "both" else dropped if method == "change" else dark_after
    kept = dict(seen=int(seen.sum()), open_water=int(dark_after.sum()), change=int(dropped.sum()), candidates=int(cand.sum()))
    perm = np.zeros(a.shape, bool) if permanent is None else np.asarray(permanent, bool)
    cand = cand & ~perm
    kept["not_permanent"] = int(cand.sum())
    masked = np.zeros(a.shape, bool)
    if slope is not None and max_slope is not None:
        masked |= np.nan_to_num(slope, nan=0.0) > float(max_slope)
    if height is not None and max_height is not None:
        masked |= np.nan_to_num(height, nan=0.0) > float(max_height)
    cand = cand & ~masked
    kept["terrain"] = int(cand.sum())
    flood = radar.sieve(cand, int(min_cells))
    kept["sieve"] = int(flood.sum())
    return dict(flood=flood, water_after=dark_after, water_before=dark_before & ~perm, seen=seen, masked=masked & seen, threshold=t,
                threshold_how=th["how"], ashman_d=th["ashman_d"], kept=kept)


def cell_km2(g: dict) -> np.ndarray:
    """Area of the cells of each grid row in km² (cells are a fixed step in degrees; rows nearer the pole are narrower)."""
    return (g["dy"] * s1.KM_LAT) * (g["dx"] * 111.320 * np.cos(np.radians(g["lat"])))


def area_km2(mask, g: dict, inside=None) -> float:
    """Square kilometres of the True cells of ``mask`` (inside the outline ``inside`` when given)."""
    m = np.asarray(mask, bool)
    if inside is not None:
        m = m & inside
    return float((m.sum(1) * cell_km2(g)).sum())


def outline_mask(g: dict, shape) -> np.ndarray:
    """True for the grid cells inside a shapely outline (None = everywhere)."""
    if shape is None:
        return np.ones(g["shape"], bool)
    from rasterio.features import rasterize

    return rasterize([(shape, 1)], out_shape=g["shape"], transform=g["transform"], fill=0, dtype="uint8").astype(bool)


def districts(g: dict, isos, level: str = "admin2", cache=None) -> dict:
    """The districts (second-level units of geoBoundaries; first-level where a country has none) on the grid.

    Returns dict(labels (int array, 0 = none), names [..], level, isos, units): cell value k belongs to names[k-1]."""
    from rasterio.features import rasterize

    from .. import placenames as P

    w, s, e, n = g["box"]
    shapes, names, used = [], [], level
    for iso in isos:
        us = P.units(iso, level, cache)
        if not us and level == "admin2":
            us, used = P.units(iso, "admin1", cache), "admin1"
        for u in us:
            b = u["geom"].bounds
            if b[2] < w or b[0] > e or b[3] < s or b[1] > n or not u["name"]:
                continue
            names.append(u["name"])
            shapes.append((u["geom"], len(names)))
    if not shapes:
        return dict(labels=np.zeros(g["shape"], "int32"), names=[], level=used, isos=list(isos))
    lab = rasterize(shapes, out_shape=g["shape"], transform=g["transform"], fill=0, dtype="int32")
    return dict(labels=lab, names=names, level=used, isos=list(isos))


def by_district(mask, g: dict, D: dict, inside=None, seen=None) -> list[dict]:
    """Flooded area per district, largest first: dict(name, km2, share (of the part of the district that the radar
    saw inside the map), district_km2 (that part))."""
    if not D["names"]:
        return []
    m = np.asarray(mask, bool)
    ok = np.ones(m.shape, bool) if inside is None else inside
    if seen is not None:
        ok = ok & seen
    wgt = np.repeat(cell_km2(g)[:, None], m.shape[1], 1)
    n = len(D["names"]) + 1
    tot = np.bincount(D["labels"][ok], weights=wgt[ok], minlength=n)
    fl = np.bincount(D["labels"][ok & m], weights=wgt[ok & m], minlength=n)
    rows = [dict(name=D["names"][k - 1], km2=float(fl[k]), district_km2=float(tot[k]), share=float(fl[k] / tot[k]) if tot[k] > 0 else 0.0) for k in range(1, n) if tot[k] > 0]
    rows.sort(key=lambda r: -r["km2"])
    return rows
