"""gismaps.sar.radar: the pre-processing steps of a radar picture, each one a small function in plain numpy.

A synthetic aperture radar (SAR) such as Sentinel-1 sends microwave pulses sideways to the ground and records how
much comes back: the *backscatter*. These functions are the steps between that measurement and a flood map:

``to_db``             backscatter as power (linear) -> decibels (a logarithmic scale that is easier to threshold)
``lee``, ``median``, ``boxcar``  speckle filters: they calm the grainy noise every radar picture has
``otsu``              the threshold that best splits a histogram with two humps (water / land)
``split_threshold``   the same on many tiles, keeping only tiles that really have two humps (large scenes)
``bimodality``        how two-humped a set of values is (Ashman's D)
``sieve``             the minimum mapping unit: drop groups of cells smaller than a size
``slope_deg``         slope of the ground from a height model (steep slopes are masked: radar shadow looks like water)
``height_above_water`` height of each cell above the nearest permanent water (a simple stand-in for HAND)
``cfar``              constant-false-alarm-rate detector: bright dots on a dark sea (ships)

Nothing here needs an account; everything works on numpy arrays, whatever route read them (Earth Engine or STAC).
"""
from __future__ import annotations

import numpy as np

#: Sentinel-1 C-band radar wavelength in millimetres (5.405 GHz)
WAVELENGTH_MM = 55.465763


def to_db(power, floor: float = 1e-5) -> np.ndarray:
    """Backscatter power (linear, e.g. gamma0 or sigma0) as decibels: ``10 * log10(power)``.

    Cells that are 0 or not a number (outside the swath) become NaN. -5 dB is bright (rough ground, towns), -12 dB
    is ordinary fields, below about -18 dB (VV) is smooth open water."""
    p = np.asarray(power, "float32")
    out = np.full(p.shape, np.nan, "float32")
    ok = np.isfinite(p) & (p > 0)
    out[ok] = 10.0 * np.log10(np.maximum(p[ok], floor))
    return out


def from_db(db) -> np.ndarray:
    """Decibels back to linear power: ``10 ** (dB / 10)``."""
    return np.power(10.0, np.asarray(db, "float32") / 10.0)


def _nan_uniform(a: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray]:
    """Mean of each ``size`` x ``size`` window ignoring NaN cells; also the share of valid cells in the window."""
    from scipy.ndimage import uniform_filter

    ok = np.isfinite(a)
    w = uniform_filter(ok.astype("float32"), size, mode="nearest")
    m = uniform_filter(np.where(ok, a, 0).astype("float32"), size, mode="nearest")
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(w > 0, m / w, np.nan), w


def boxcar(power, size: int = 5) -> np.ndarray:
    """The simplest speckle filter: the mean of a ``size`` x ``size`` window (blurs edges). Works on linear power."""
    a = np.asarray(power, "float32")
    m, _ = _nan_uniform(a, size)
    return np.where(np.isfinite(a), m, np.nan).astype("float32")


def median(power, size: int = 5) -> np.ndarray:
    """Focal median: each cell becomes the median of its ``size`` x ``size`` window. Keeps edges better than a mean."""
    from scipy.ndimage import median_filter

    a = np.asarray(power, "float32")
    ok = np.isfinite(a)
    out = median_filter(np.where(ok, a, 0), size=size, mode="nearest")
    return np.where(ok, out, np.nan).astype("float32")


def lee(power, size: int = 7, looks: float = 4.4) -> np.ndarray:
    """The Lee speckle filter (Lee 1980) on linear power.

    In a flat area the grain of a radar picture has a known strength: its standard deviation is the mean divided by
    the square root of the number of looks (Sentinel-1 IW GRD: about 4.4 looks). The filter compares the variation
    it finds in each window with that expected grain: where the window holds only grain, the cell becomes the window
    mean; where it holds a real edge (far more variation), the cell is left almost as it was.

    ``out = mean + k * (cell - mean)``, with ``k = signal variance / total variance`` between 0 and 1."""
    a = np.asarray(power, "float32")
    mean, _ = _nan_uniform(a, size)
    sq, _ = _nan_uniform(a * a, size)
    var = np.maximum(sq - mean * mean, 0)
    noise = mean * mean / float(looks)                       # variance the grain alone would give
    with np.errstate(invalid="ignore", divide="ignore"):
        k = np.clip((var - noise) / np.maximum(var, 1e-12), 0, 1)
    return np.where(np.isfinite(a), mean + k * (a - mean), np.nan).astype("float32")


FILTERS = {"lee": lee, "median": median, "boxcar": boxcar, "none": lambda a, size=1: np.asarray(a, "float32")}


def speckle(power, how: str = "lee", size: int = 7) -> np.ndarray:
    """One of the speckle filters by name: "lee", "median", "boxcar" or "none"."""
    if how not in FILTERS:
        raise ValueError(f"speckle filter must be one of {', '.join(FILTERS)} (got {how!r})")
    return FILTERS[how](power, size=size)


def otsu(values, bins: int = 256, lo: float | None = None, hi: float | None = None) -> float:
    """Otsu's threshold (Otsu 1979): the cut that makes the two groups it creates as different from each other as
    possible (largest between-class variance). ``values`` in decibels; NaN ignored."""
    v = np.asarray(values, "float64").ravel()
    v = v[np.isfinite(v)]
    if v.size < 16:
        raise ValueError("too few cells for a threshold")
    lo = np.percentile(v, 0.5) if lo is None else lo
    hi = np.percentile(v, 99.5) if hi is None else hi
    hist, edges = np.histogram(v, bins=bins, range=(lo, hi))
    mid = 0.5 * (edges[:-1] + edges[1:])
    w0 = np.cumsum(hist).astype("float64")
    w1 = w0[-1] - w0
    s0 = np.cumsum(hist * mid)
    with np.errstate(invalid="ignore", divide="ignore"):
        m0 = s0 / w0
        m1 = (s0[-1] - s0) / w1
        between = w0 * w1 * (m0 - m1) ** 2
    between[~np.isfinite(between)] = -1
    return float(edges[int(np.argmax(between)) + 1])


def bimodality(values, threshold: float) -> dict:
    """How clearly ``values`` split into two humps at ``threshold``.

    Returns Ashman's D (above 2 = two clearly separate humps), the share of cells below the threshold, and the two
    means. A scene with very little water has ``share_low`` near 0 and its Otsu threshold cannot be trusted."""
    v = np.asarray(values, "float64").ravel()
    v = v[np.isfinite(v)]
    a, b = v[v < threshold], v[v >= threshold]
    if a.size < 8 or b.size < 8:
        return dict(ashman_d=0.0, share_low=float(a.size) / max(1, v.size), mean_low=float("nan"), mean_high=float("nan"))
    d = np.sqrt(2.0) * abs(a.mean() - b.mean()) / np.sqrt(a.var() + b.var() + 1e-12)
    return dict(ashman_d=float(d), share_low=float(a.size) / v.size, mean_low=float(a.mean()), mean_high=float(b.mean()))


def split_threshold(db, tile: int = 200, min_d: float = 2.0, min_share: float = 0.1, most: int = 400) -> dict:
    """Split-based thresholding (after Martinis et al. 2009 and Chini et al. 2017): the threshold of a large scene
    where water is a small part.

    The scene is cut into tiles; Otsu's threshold is computed in each; only tiles with two real humps (Ashman's
    D >= ``min_d`` and at least ``min_share`` of the cells on each side) are kept; the answer is the median of their
    thresholds. Returns dict(threshold, tiles_used, tiles_tried, thresholds)."""
    a = np.asarray(db, "float32")
    ny, nx = a.shape
    found, tried = [], 0
    for j in range(0, ny - tile // 2, tile):
        for i in range(0, nx - tile // 2, tile):
            t = a[j:j + tile, i:i + tile]
            if np.isfinite(t).mean() < 0.8:
                continue
            tried += 1
            if tried > most:
                break
            try:
                th = otsu(t)
            except ValueError:
                continue
            b = bimodality(t, th)
            if b["ashman_d"] >= min_d and min_share <= b["share_low"] <= 1 - min_share:
                found.append(th)
    return dict(threshold=float(np.median(found)) if found else None, tiles_used=len(found), tiles_tried=tried, thresholds=found)


def sieve(mask, min_cells: int = 8, connect8: bool = True) -> np.ndarray:
    """The minimum mapping unit: keep only groups of touching True cells with at least ``min_cells`` cells.

    Single flagged cells are mostly left-over speckle; a real flood is a patch."""
    from scipy import ndimage as ndi

    m = np.asarray(mask, bool)
    if min_cells <= 1:
        return m
    lab, n = ndi.label(m, structure=np.ones((3, 3)) if connect8 else None)
    if n == 0:
        return m
    size = np.bincount(lab.ravel())
    keep = size >= min_cells
    keep[0] = False
    return keep[lab]


def slope_deg(dem, dx_m: float, dy_m: float) -> np.ndarray:
    """Slope of the ground in degrees from a height model with cells ``dx_m`` wide and ``dy_m`` tall (metres)."""
    z = np.asarray(dem, "float32")
    gy, gx = np.gradient(z, dy_m, dx_m)
    return np.degrees(np.arctan(np.hypot(gx, gy))).astype("float32")


def height_above_water(dem, water, max_cells: int = 4000) -> np.ndarray:
    """Height of each cell above the nearest permanent-water cell (straight-line nearest), in metres.

    This is a simple stand-in for HAND (height above nearest drainage, Rennó et al. 2008), which follows the flow
    path of water downhill and needs a hydrological model of the whole catchment. Cells far above the nearest river
    or lake cannot be flooded by it; they are masked. Where there is no permanent water at all the result is 0."""
    from scipy import ndimage as ndi

    z = np.asarray(dem, "float32")
    w = np.asarray(water, bool)
    if not w.any():
        return np.zeros_like(z)
    idx = ndi.distance_transform_edt(~w, return_distances=False, return_indices=True)
    return (z - z[idx[0], idx[1]]).astype("float32")


def cfar(db, sea, guard: int = 4, background: int = 16, k: float = 5.0, min_cells: int = 2, max_cells: int = 400) -> dict:
    """A cell-averaging CFAR ship detector (constant false alarm rate) on a picture in decibels.

    For every sea cell the mean and the spread of the sea around it are measured in a ring (a ``background`` window
    without its inner ``guard`` window, so that the ship itself does not count). A cell is a detection when it is
    more than ``k`` spreads brighter than that mean. Touching detections are joined into one target; targets smaller
    than ``min_cells`` (noise) or larger than ``max_cells`` (islands, coast) are dropped.

    Returns dict(mask, row, col, cells, extent (longest span in cells), peak_db, contrast_db) with one entry per target."""
    from scipy import ndimage as ndi
    from scipy.ndimage import uniform_filter

    a = np.asarray(db, "float32")
    sea = np.asarray(sea, bool) & np.isfinite(a)
    v = np.where(sea, a, 0).astype("float64")
    n = sea.astype("float64")
    so, si = 2 * background + 1, 2 * guard + 1

    def ring(x):
        return uniform_filter(x, so, mode="constant") * so * so - uniform_filter(x, si, mode="constant") * si * si

    cnt = ring(n)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = ring(v) / cnt
        var = np.maximum(ring(v * v) / cnt - mean * mean, 0)
    sd = np.sqrt(var)
    hit = sea & (cnt > 0.3 * (so * so - si * si)) & (a > mean + k * np.maximum(sd, 0.5))
    lab, m = ndi.label(hit, structure=np.ones((3, 3)))
    out = dict(mask=np.zeros(a.shape, bool), row=[], col=[], cells=[], extent=[], peak_db=[], contrast_db=[])
    if m == 0:
        return out
    size = np.bincount(lab.ravel(), minlength=m + 1)
    idx = [i for i in range(1, m + 1) if min_cells <= size[i] <= max_cells]
    if not idx:
        return out
    com = ndi.center_of_mass(hit, lab, idx)
    peak = ndi.maximum(a, lab, idx)
    back = ndi.mean(np.where(np.isfinite(mean), mean, 0), lab, idx)
    keep = np.zeros(m + 1, bool)
    keep[idx] = True
    boxes = ndi.find_objects(lab)
    spans = [(boxes[i - 1][0].stop - boxes[i - 1][0].start, boxes[i - 1][1].stop - boxes[i - 1][1].start) for i in idx]
    out.update(mask=keep[lab], row=[c[0] for c in com], col=[c[1] for c in com], cells=[int(size[i]) for i in idx],
               extent=[float(np.hypot(h - 1, w - 1) + 1) for h, w in spans],
               peak_db=[float(p) for p in np.atleast_1d(peak)], contrast_db=[float(p - b) for p, b in zip(np.atleast_1d(peak), np.atleast_1d(back))])
    return out
