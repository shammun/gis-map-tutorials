"""gismaps.sar.insar: ground that sinks, measured from space by radar interferometry (InSAR).

    from gismaps.sar import insar
    made = insar.make(preset="mexico_city", outputs=("poster", "gif", "video", "page"))
    made = insar.make(lat=35.55, lon=51.15, radius_km=60, source="iran", theme="paper_atlas")
    print(insar.frames_at(lat=19.43, lon=-99.13))           # which LiCSAR frames cover a point

    python -m gismaps.sar motion --preset mexico_city --outputs poster,gif,video

A radar measures not only how much comes back but also the *phase* of the wave: where in its 5.5 cm cycle it
returns. Two pictures of the same ground from the same orbit, days apart, give a phase difference (an
interferogram): if the ground moved by a few millimetres towards or away from the satellite in between, the phase
shifts by that fraction of half a wavelength. Chaining interferograms date to date gives the movement over years.

Two sources of ready-made, open products (the heavy processing is already done by their makers):

``source="licsar"``  COMET LiCSAR: unwrapped Sentinel-1 interferograms of a *frame*, read as small windows straight
                     from the public JASMIN store, no account. This module chains them into a time series
                     (``chain``), turns phase into millimetres (``los_mm``) and fits a rate. The result is movement
                     in the *line of sight* of the satellite (positive = towards it).
``source="iran"``    the nationwide map of vertical land subsidence of Iran 2014-2020 from Sentinel-1
                     (Haghshenas Haghighi and Motagh 2024, Science Advances; Zenodo, CC BY 4.0): a finished rate map.

What the simple chain does not do: it does not correct for the atmosphere (water vapour delays the wave; over one
pair that can mimic a centimetre of motion, but it cancels along a chain except for the first and last date), it
does not repair unwrapping errors, and it measures against a reference area that is *assumed* to stand still.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
from pathlib import Path

import numpy as np

from .. import credit
from . import places as PL
from . import radar
from . import s1
from . import sheet as SH

LICSAR = "https://gws-access.jasmin.ac.uk/public/nceo_geohazards/LiCSAR_products.public"
FRAMES = "https://gws-access.jasmin.ac.uk/public/nceo_geohazards/shared/frames/frames.csv"
IRAN = "https://zenodo.org/api/records/10815578/files/Iran_subsidence_rate_2014-2020_Sentinel-1_InSAR_desc_v1.0.0.tif/content"
UA = {"User-Agent": "gismaps-tutorials/0.1"}
RAD_TO_MM = -radar.WAVELENGTH_MM / (4 * math.pi)        # one radian of phase = 4.41 mm; the minus makes "towards the satellite" positive
OUTPUTS = ("poster", "gif", "video", "page")
CHARTS = ("series", "profile")
SOURCES = ("licsar", "iran")
LICSAR_CREDIT = ("LiCSAR contains modified Copernicus Sentinel data {years} analysed by the Centre for the Observation and Modelling of Earthquakes, Volcanoes and Tectonics (COMET). "
                 "LiCSAR uses JASMIN, the UK's collaborative data analysis environment (http://jasmin.ac.uk)")
IRAN_CREDIT = "Subsidence rate: Haghshenas Haghighi & Motagh (2024), Science Advances 10, eadk3039; data doi:10.5281/zenodo.10815578 (CC BY 4.0); contains modified Copernicus Sentinel data 2014-2020"

PRESETS = {
    "mexico_city": dict(
        label="Mexico City: the sinking lake bed", source="licsar", frame="143D_07132_131313", box=(-99.36, 19.19, -98.86, 19.66), country="Mexico",
        years="2018-2020", pairs=40, reference=(19.40, -99.22), theme="classic_dark", chart="series",
        points=[("Zócalo (city centre)", 19.4326, -99.1332), ("Airport", 19.4361, -99.0719)],
        title="Mexico City is sinking into its old lake bed",
        story="Mexico City stands on the clays of the former Lake Texcoco. Pumping groundwater from beneath them lets the clay "
              "compact, and the ground goes down with it. Subsidence rates there reach 50 cm a year and have been mostly constant since "
              "at least 1950 (Chaussard et al. 2021). The hills of volcanic rock to the west, taken here as the still "
              "reference, do not move.",
        facts=[dict(text="Subsidence rates \"have been mostly constant in Mexico City since at least 1950 and reach 50 cm/year\" (115 years of levelling, 24 years of InSAR, 14 years of GPS)",
                    source="Chaussard, Havazli, Fattahi, Cabral-Cano & Solano-Rojas (2021), Journal of Geophysical Research: Solid Earth 126, e2020JB020648",
                    url="https://doi.org/10.1029/2020JB020648")]),
    "tehran_plains": dict(
        label="Tehran's plains: farms that sink", source="iran", box=(50.45, 35.20, 51.95, 36.05), country="Iran", theme="paper_atlas", chart="profile",
        title="The plains round Tehran are going down",
        story="South-west of Tehran and on the Varamin and Hashtgerd plains, wells for farms and the city have drawn the groundwater "
              "down for decades, and the land above the emptied aquifers sinks. A nationwide Sentinel-1 survey for 2014 to 2020 found "
              "about 56,000 km² of Iran subsiding, some 3.5 per cent of the country (Haghshenas Haghighi & Motagh 2024).",
        facts=[dict(text="About 56,000 km² (3.5 %) of Iran's area is subject to land subsidence; about 3,000 km² sinks faster than 10 cm/yr (Sentinel-1, 2014-2020)",
                    source="Haghshenas Haghighi & Motagh (2024), Science Advances 10(19), eadk3039", url="https://doi.org/10.1126/sciadv.adk3039")]),
    "central_valley": dict(
        label="San Joaquin Valley: the pumped aquifer", source="licsar", frame="137A_05266_171717", box=(-120.25, 35.75, -119.05, 36.60), country="United States of America",
        years="2020-2022", pairs=40, reference=(36.55, -119.10), theme="sand_terracotta", chart="series", points=[("Corcoran", 36.0980, -119.5604)],
        title="California's San Joaquin Valley: the ground follows the water table down",
        story="In dry years the farms of the San Joaquin Valley pump far more groundwater than rain puts back, and the valley floor "
              "sinks in broad bowls, here round Corcoran during the drought of 2020 to 2022. The foothills of the Sierra Nevada at "
              "the map's north-east corner are taken as the still reference."),
}


# ------------------------------------------------------------------------------------------------------ small helpers
def _get(url: str, timeout: float = 120, tries: int = 4) -> bytes:
    """The bytes at an address; a broken or cut-off download is tried again (up to ``tries`` times)."""
    import http.client
    import time
    import urllib.error
    import urllib.request

    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                data = r.read()
                n = r.headers.get("Content-Length")
                if n is not None and len(data) != int(n):
                    raise http.client.IncompleteRead(data, int(n) - len(data))
                return data
        except urllib.error.HTTPError:
            raise
        except (OSError, http.client.HTTPException):
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def _d(s: str) -> dt.date:
    return dt.datetime.strptime(s, "%Y%m%d").date()


def los_mm(phase_rad):
    """Unwrapped phase in radians -> movement along the line of sight in millimetres (positive = towards the
    satellite, i.e. mostly up). One full cycle (2 pi) is half a wavelength: 27.7 mm for Sentinel-1."""
    return np.asarray(phase_rad, "float32") * RAD_TO_MM


def frames_at(lat: float, lon: float, cache=None) -> list[dict]:
    """The LiCSAR frames whose outline holds a point: [dict(frame, direction, files)], from COMET's frame list."""
    import csv
    import io

    from shapely import wkb
    from shapely.geometry import Point

    f = s1.cache_dir(cache) / "licsar_frames.csv"
    if not f.exists():
        f.write_bytes(_get(FRAMES))
    csv.field_size_limit(10 ** 9)
    pt = Point(lon, lat)
    out = []
    for r in csv.DictReader(io.StringIO(f.read_text(encoding="utf-8", errors="replace"))):
        try:
            if wkb.loads(bytes.fromhex(r["the_geom"])).contains(pt):
                out.append(dict(frame=r["frame"], direction="descending" if "D_" in r["frame"] else "ascending", files=int(r.get("files") or 0)))
        except Exception:  # noqa: BLE001
            continue
    return out


def pairs_of(frame: str, cache=None) -> list[str]:
    """Every interferogram of a frame ("YYYYMMDD_YYYYMMDD", first date _ second date), from the store's listing."""
    f = s1.cache_dir(cache) / f"licsar_pairs_{frame}_{dt.date.today().isoformat()}.json"
    if f.exists():
        return json.loads(f.read_text())
    url = f"{LICSAR}/{int(frame[:3])}/{frame}/interferograms/"
    ps = sorted(set(re.findall(r'href="(\d{8}_\d{8})/?"', _get(url).decode("utf-8", "replace"))))
    if not ps:
        raise RuntimeError(f"no interferograms listed for frame {frame} (is the frame id right? see insar.frames_at)")
    f.write_text(json.dumps(ps))
    return ps


def _read_pair(frame: str, pair: str, box, cache=None):
    """One interferogram window: (unwrapped phase in rad with NaN = no data, coherence 0..1, transform) or None
    when the store refuses the file (some are not public)."""
    import rasterio
    from rasterio.windows import from_bounds

    f = s1.cache_dir(cache) / f"licsar_{frame}_{pair}_{s1._key([round(v, 4) for v in box])}.npz"
    if f.exists():
        z = np.load(f)
        return (z["unw"], z["cc"], tuple(z["tr"])) if z["ok"] else None
    base = f"{LICSAR}/{int(frame[:3])}/{frame}/interferograms/{pair}/{pair}"
    try:
        with rasterio.Env(**s1.GDAL_ENV):
            with rasterio.open(base + ".geo.unw.tif") as ds:
                w = from_bounds(*box, ds.transform).round_offsets().round_lengths()
                unw = ds.read(1, window=w, boundless=True, fill_value=0).astype("float32")
                tr = ds.window_transform(w)
            with rasterio.open(base + ".geo.cc.tif") as ds:
                cc = ds.read(1, window=from_bounds(*box, ds.transform).round_offsets().round_lengths(), boundless=True, fill_value=0).astype("float32") / 255.0
        if cc.shape != unw.shape:
            cc = np.ones_like(unw)
        unw[unw == 0] = np.nan
        np.savez_compressed(f, unw=unw, cc=cc, tr=np.array([tr.a, tr.b, tr.c, tr.d, tr.e, tr.f]), ok=True)
        return unw, cc, (tr.a, tr.b, tr.c, tr.d, tr.e, tr.f)
    except Exception:  # noqa: BLE001  (403 for a file that is not public, or a broken file: this pair is skipped)
        np.savez_compressed(f, unw=np.zeros(1), cc=np.zeros(1), tr=np.zeros(6), ok=False)
        return None


def chain(frame: str, box, start: str, end: str, pairs: int = 40, reference=None, min_coherence: float = 0.25, cache=None, log=print) -> dict:
    """A time series from a chain of interferograms: date A to B, B to C, C to D ...

    From the first date of the period, the chain hops to a later date for which an interferogram exists and can be
    read, choosing hops of about (period / ``pairs``) days; a hop whose file is refused is replaced by the next best
    one from the same date. Each interferogram has an unknown constant, so the median phase of the reference area
    (cells within about 1 km of ``reference=(lat, lon)``; or, with None, the most coherent tenth of the map) is
    taken off first. Phase becomes millimetres (``los_mm``) and the hops are added up.

    Returns dict(dates [date], cum (n_dates, H, W) mm line-of-sight since the first date, rate (mm/yr, straight-line
    fit), coherence (mean), lon, lat (cell centres), pairs_used, pairs_refused, reference (lat, lon) or None)."""
    from concurrent.futures import ThreadPoolExecutor

    d0, d1 = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    allp = [p for p in pairs_of(frame, cache) if d0 <= _d(p[:8]) and _d(p[9:]) <= d1]
    if not allp:
        raise ValueError(f"frame {frame} has no interferograms between {start} and {end}")
    by_first: dict = {}
    for p in allp:
        by_first.setdefault(p[:8], []).append(p)
    hop = max(12.0, (d1 - d0).days / max(4, int(pairs)))
    refused: set = set()
    store: dict = {}

    def plan() -> list[str]:
        """The chain as planned from the listing alone: from each date the pair whose length is nearest the hop."""
        path, cur = [], min(by_first)
        while cur is not None and len(path) < int(pairs) * 2:
            cands = [p for p in by_first.get(cur, []) if p not in refused]
            if not cands:
                later = sorted(k for k in by_first if k > cur)
                if path or not later:
                    break
                cur = later[0]
                continue
            best = min(cands, key=lambda p: abs((_d(p[9:]) - _d(p[:8])).days - hop))
            path.append(best)
            cur = best[9:]
        return path

    used = []
    with ThreadPoolExecutor(8) as ex:                          # the files are read eight at a time; refused ones are planned round
        for _round in range(8):
            used = plan()
            todo = [p for p in used if p not in store]
            for p, r in zip(todo, ex.map(lambda q: _read_pair(frame, q, box, cache), todo)):
                if r is None:
                    refused.add(p)
                else:
                    store[p] = r
            log(f"  {len(store)} interferograms read" + (f", {len(refused)} refused by the store: planning round them" if refused & set(used) else ""))
            if not refused & set(used):
                break
    used = [p for p in used if p in store]
    for i in range(1, len(used)):                              # (keep only the unbroken start of the chain)
        if used[i][:8] != used[i - 1][9:]:
            log(f"  the chain stops at {used[i - 1][9:]}: no readable interferogram starts there")
            used = used[:i]
            break
    got = [store[p] for p in used]
    refused = sorted(refused)
    if len(used) < 3:
        raise RuntimeError(f"only {len(used)} interferograms of frame {frame} could be read for {start} to {end} (the store refuses many files of some frames and years); "
                           "try other years or another frame (insar.frames_at)")
    shape = got[0][0].shape
    got = [g for g in got if g[0].shape == shape]
    tr = got[0][2]
    lon = tr[2] + (np.arange(shape[1]) + 0.5) * tr[0]
    lat = tr[5] + (np.arange(shape[0]) + 0.5) * tr[4]
    coh = np.nanmean(np.stack([g[1] for g in got]), 0)
    if reference is not None:
        rr, rc = int(np.argmin(abs(lat - reference[0]))), int(np.argmin(abs(lon - reference[1])))
        ref = np.zeros(shape, bool)
        ref[max(0, rr - 8):rr + 9, max(0, rc - 8):rc + 9] = True
    else:
        ref = coh >= np.nanquantile(coh, 0.9)
    dates = [_d(used[0][:8])]
    incs, valid = [], []
    for p, (unw, cc, _t) in zip(used, got):
        good = np.isfinite(unw) & (cc >= min_coherence)
        r = good & ref
        if r.sum() < 20:
            r = good
        mm = los_mm(unw - np.nanmedian(unw[r])) if r.any() else np.full(shape, np.nan, "float32")
        incs.append(np.where(good, mm, np.nan))
        valid.append(good)
        dates.append(_d(p[9:]))
    incs = np.stack(incs)
    days = np.array([(b - a).days for a, b in zip(dates[:-1], dates[1:])], "float32")
    share = np.mean(valid, 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean_rate = np.nansum(incs, 0) / np.maximum((np.stack(valid) * days[:, None, None]).sum(0), 1e-6)          # mm per day over the hops that have data
    fill = np.where(np.isfinite(incs), incs, mean_rate[None] * days[:, None, None])                                 # a missing hop is bridged at the cell's own mean rate
    cum = np.concatenate([np.zeros((1,) + shape, "float32"), np.cumsum(fill, 0)]).astype("float32")
    cum[:, share < 0.85] = np.nan                                                                                   # too many missing hops: left blank
    t = np.array([(d - dates[0]).days / 365.25 for d in dates], "float32")
    tm = t - t.mean()
    rate = (tm[:, None, None] * (cum - cum.mean(0))).sum(0) / (tm ** 2).sum()
    return dict(dates=dates, cum=cum, rate=rate.astype("float32"), coherence=coh, lon=lon, lat=lat, pairs_used=used, pairs_refused=refused,
                reference=tuple(reference) if reference is not None else None, ref_mask=ref, years=t)


def iran_rate(box, cache=None, log=print) -> dict:
    """The published vertical rate of Iran 2014-2020 over a box, in mm/yr (negative = sinking). The file gives
    centimetres per year with sinking positive, and holds values only inside the subsiding areas."""
    import rasterio
    from rasterio.windows import from_bounds

    f = s1.cache_dir(cache) / "Iran_subsidence_rate_2014-2020_v1.0.0.tif"
    if not f.exists():
        log("fetching the Iran subsidence map (39 MB, once)")
        part = f.with_suffix(".part")
        part.write_bytes(_get(IRAN, 600))
        part.replace(f)
    with rasterio.open(f) as ds:
        b = ds.bounds
        if box[2] < b.left or box[0] > b.right or box[3] < b.bottom or box[1] > b.top:
            raise ValueError("this map lies outside Iran: source=\"iran\" covers Iran only; use source=\"licsar\" elsewhere")
        w = from_bounds(*box, ds.transform).round_offsets().round_lengths()
        a = ds.read(1, window=w, boundless=True, fill_value=np.nan).astype("float32")
        tr = ds.window_transform(w)
        nd = ds.nodata
    if nd is not None and not np.isnan(nd):
        a[a == nd] = np.nan
    lon = tr.c + (np.arange(a.shape[1]) + 0.5) * tr.a
    lat = tr.f + (np.arange(a.shape[0]) + 0.5) * tr.e
    return dict(rate=-10.0 * a, lon=lon, lat=lat)


def onto(a: np.ndarray, lon, lat, g: dict) -> np.ndarray:
    """A regular latitude-longitude array onto the map grid (nearest cell)."""
    cols = np.round((g["lon"] - lon[0]) / (lon[1] - lon[0])).astype(int)
    rows = np.round((g["lat"] - lat[0]) / (lat[1] - lat[0])).astype(int)
    ok_c, ok_r = (cols >= 0) & (cols < len(lon)), (rows >= 0) & (rows < len(lat))
    out = np.full(a.shape[:-2] + (len(rows), len(cols)), np.nan, "float32")
    sub = a[..., np.clip(rows, 0, len(lat) - 1)[:, None], np.clip(cols, 0, len(lon) - 1)[None, :]]
    m = ok_r[:, None] & ok_c[None, :]
    out[..., m] = sub[..., m]
    return out


def hillshade(dem, g: dict, azimuth: float = 315.0, altitude: float = 45.0, z: float = 2.0) -> np.ndarray:
    """Shaded relief 0..1 of a height model on the grid (light from the north-west)."""
    dx = g["dx"] * 111320.0 * math.cos(math.radians(float(g["lat"].mean())))
    gy, gx = np.gradient(np.nan_to_num(dem, nan=0.0) * z, g["dy"] * 110574.0, dx)
    slope, aspect = np.arctan(np.hypot(gx, gy)), np.arctan2(gy, -gx)
    az, alt = math.radians(360 - azimuth + 90), math.radians(altitude)
    return np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect), 0, 1).astype("float32")


def nice_vmax(v: float) -> float:
    return next((s for s in (5, 10, 20, 30, 50, 80, 100, 150, 200, 300, 400, 500) if s >= v), 500.0)


# ---------------------------------------------------------------------------------------------------------- the maker
def make(preset=None, country=None, region=None, lat=None, lon=None, radius_km=None, box=None, source=None, frame=None, years=None, pairs=None, reference=None,
         points=None, vertical: bool = False, vmax=None, theme=None, background=None, palette=None, chart=None, icon=None, boundaries="default",
         orientation: str = "landscape", title=None, outputs=("poster",), fast: bool = True, out_dir="out", name=None, author=credit.AUTHOR, data: str = "recorded",
         cache=None, log=print) -> dict:
    """A map of ground motion from radar interferometry, with the time series of chosen points.

    Parameters
    ----------
    preset : one of ``PRESETS``
    country, region / lat, lon, radius_km / box : where (keep it small: a city and its surroundings, up to about 150 km)
    source : "licsar" (interferograms chained here; anywhere COMET has a frame) or "iran" (the published rate map of Iran)
    frame : the LiCSAR frame id; None = the frame of ``insar.frames_at`` with most files that holds the centre
    years : the period to chain, "2018-2020" or (first, last) (LiCSAR; default: the three newest years the frame has,
        looked up in the store's listing when you run it)
    data : with a preset, "recorded" (its own years, for exact reproduction) or "latest" (the three newest years of
        interferograms of the preset's frame). The Iran map has one published version (2014-2020) only.
    pairs : about how many interferograms to chain (default 40 in quick mode, 60 in full; more = finer time steps, slower)
    reference : (lat, lon) of ground taken as still; None = the most coherent tenth of the map
    points : [(name, lat, lon)] whose time series are drawn; the fastest-sinking cell is always added
    vertical : False = line-of-sight movement as measured; True = divided by the cosine of 39° as if all movement
        were up-down (LiCSAR only; said on the map)
    vmax : the end of the colour scale in mm per year (None = chosen from the data)
    palette : "blue_orange", "teal_brown" or "purple_green" (the two-sided colours; default the theme's)
    chart : "series" (movement of the points over time; LiCSAR) or "profile" (the rate along a west-east line
        through the fastest cell)
    theme, background, icon, boundaries, orientation, title, outputs, fast, author : as the other explorers

    Returns a dict with the paths made, ``numbers``, ``command``, ``credits``, ``record`` and ``data``."""
    from ..look import mapkit as MK
    from ..look import themes as T

    given = dict(country=country, region=region, lat=lat, lon=lon, radius_km=radius_km, box=box, source=source, frame=frame, years=years, pairs=pairs, reference=reference,
                 points=points, theme=theme, chart=chart, title=title)
    story, facts, P = "", [], {}
    if data not in ("recorded", "latest"):
        raise ValueError(f'data must be "recorded" or "latest" (got {data!r})')
    if preset:
        if preset not in PRESETS:
            raise ValueError(f"no preset named {preset!r}; the presets are {', '.join(PRESETS)}")
        P = PRESETS[preset]
        story, facts = P.get("story", ""), P.get("facts", [])
        if data == "latest" and years is None and P.get("source") == "licsar":
            given["years"] = "latest"
            story, facts = "", []                                 # (the preset's story and reported facts are about its own years)
        placed = any(given[k] is not None for k in ("country", "region", "lat", "lon", "box"))
        for k in given:
            if given[k] is None and k in P and not (placed and k in ("country", "box", "title", "frame", "reference", "points")):
                given[k] = P[k]
        if not placed:
            given["country"] = None
    country, region, lat, lon, radius_km, box, source, frame, years, pairs, reference, points, theme, chart, title = (given[k] for k in given)
    source = (source or "licsar").lower()
    if source not in SOURCES:
        raise ValueError(f"source must be one of {', '.join(SOURCES)} (got {source!r})")
    chart = (chart or ("series" if source == "licsar" else "profile")).lower()
    if chart not in CHARTS:
        raise ValueError(f"chart must be one of {', '.join(CHARTS)} (got {chart!r})")
    if chart == "series" and source != "licsar":
        raise ValueError("chart=\"series\" needs a time series: use source=\"licsar\", or chart=\"profile\" with the Iran rate map")
    if orientation not in ("landscape", "portrait"):
        raise ValueError(f"orientation must be landscape or portrait (got {orientation!r})")
    if palette not in (None, "", "theme") and palette not in T.DIVERGING:
        raise ValueError(f"palette must be one of {', '.join(T.DIVERGING)} for this two-sided map (got {palette!r})")
    outputs = tuple(o for o in __import__("gismaps.sar.floods", fromlist=["x"]).parse_outputs(outputs))
    th = T.get(theme, background=background, diverging=palette if palette not in (None, "", "theme") else None)
    lay = MK.LAYOUTS[orientation]
    where = PL.locate(country, region, lat, lon, radius_km, box, aspect=lay["map"][2] / lay["map"][3], cache=cache)
    if preset and P.get("country") and not where.get("country"):
        where["country"] = P["country"]
    w_, s_, e_, n_ = where["box"]
    if max(e_ - w_, n_ - s_) > 3.0:
        raise ValueError(f"the map would be {max(e_ - w_, n_ - s_):.1f} degrees wide: ground-motion maps here are for a city and its surroundings (limit 3 degrees); choose a point and a radius")
    log(f"place: {where['label']} ({where['kind']}); box {', '.join(f'{v:.3f}' for v in where['box'])}")
    g = s1.grid(where["box"], 0.9e6 if fast else 2.5e6, cell_m=None)
    if g["cell_m"] < 100:
        g = s1.grid(where["box"], cell_m=100.0)
    series = None
    if source == "licsar":
        if not frame:
            cy, cx = (s_ + n_) / 2, (w_ + e_) / 2
            fs = sorted(frames_at(cy, cx, cache), key=lambda f: -f["files"])
            if not fs:
                raise ValueError("COMET LiCSAR has no frame over this place (it covers the tectonic and volcanic belts, not the whole land); see insar.frames_at")
            frame = fs[0]["frame"]
            log(f"frame: {frame} ({fs[0]['direction']}; others here: {', '.join(f['frame'] for f in fs[1:]) or 'none'})")
        if years in (None, "", "latest"):
            ends = [_d(p[9:]) for p in pairs_of(frame, cache)]
            if not ends:
                raise ValueError(f"frame {frame} has no interferograms in the store")
            newest = max(ends)
            years = (newest.year - 2, newest.year)
            log(f"latest data: the newest interferogram of frame {frame} ends {newest.isoformat()} (store listing of {dt.date.today().isoformat()}); chaining {years[0]}-{years[1]}")
            if (dt.date.today() - newest).days > 400:
                log(f"note: this frame has no interferogram newer than {newest.isoformat()}: the newest years it has are used")
        if isinstance(years, str):
            years = [int(v) for v in years.replace("–", "-").split("-")]
        if isinstance(years, int):
            years = (years, years)
        start, end = f"{int(years[0])}-01-01", f"{int(years[-1])}-12-31"
        npairs = int(pairs or (40 if fast else 60))
        if not 4 <= npairs <= 150:
            raise ValueError("pairs must be between 4 and 150")
        log(f"chaining about {npairs} interferograms of frame {frame}, {years[0]} to {years[-1]}")
        ch = chain(frame, where["box"], start, end, npairs, reference, cache=cache, log=log)
        k = 1.0 / math.cos(math.radians(39.0)) if vertical else 1.0
        rate = onto(ch["rate"] * k, ch["lon"], ch["lat"], g)
        cum = onto(ch["cum"] * k, ch["lon"], ch["lat"], g)
        series = dict(dates=ch["dates"], years=ch["years"], cum=cum)
        sense = "vertical movement (if all of it is up-down)" if vertical else "movement along the satellite's line of sight"
        period = f"{ch['dates'][0].isoformat()} to {ch['dates'][-1].isoformat()}"
        log(f"chain: {len(ch['pairs_used'])} interferograms, {period}; {len(ch['pairs_refused'])} refused by the store")
        creds = [LICSAR_CREDIT.format(years="–".join(sorted({str(ch['dates'][0].year), str(ch['dates'][-1].year)})))]
    else:
        ir = iran_rate(where["box"], cache, log)
        rate = onto(ir["rate"], ir["lon"], ir["lat"], g)
        sense, period = "vertical movement", "2014 to 2020"
        creds = [IRAN_CREDIT]
        ch = None
    if not np.isfinite(rate).any():
        raise ValueError("no ground-motion values inside this map (for source=\"iran\" the file only holds the subsiding areas)")
    try:
        dem = s1.elevation(g, cache, log)
        shade = hillshade(dem, g)
        creds.append("Relief: Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA")
    except Exception as ex:  # noqa: BLE001
        log(f"relief not available ({type(ex).__name__}); a flat ground is drawn")
        shade = np.full(g["shape"], 0.7, "float32")
    inside = __import__("gismaps.sar.flooding", fromlist=["x"]).outline_mask(g, where.get("shape"))
    r_in = np.where(inside, rate, np.nan)
    from scipy.ndimage import median_filter

    smooth = median_filter(np.nan_to_num(r_in, nan=0.0), 5)
    smooth[~np.isfinite(r_in)] = np.nan
    iy, ix = np.unravel_index(int(np.nanargmin(smooth)), smooth.shape)
    fastest = float(smooth[iy, ix])
    vm = float(vmax) if vmax else nice_vmax(abs(np.nanpercentile(r_in, 0.5)) * 0.9)
    pts = [("Fastest cell", float(g["lat"][iy]), float(g["lon"][ix]))] + [(str(a), float(b), float(c)) for a, b, c in (points or [])]
    pts = [(nm, la, lo) for nm, la, lo in pts if s_ < la < n_ and w_ < lo < e_][:5]
    rc = [(int(np.argmin(abs(g["lat"] - la))), int(np.argmin(abs(g["lon"] - lo)))) for _nm, la, lo in pts]

    def at(a2, r, c):
        v = a2[max(0, r - 1):r + 2, max(0, c - 1):c + 2]
        return float(np.nanmedian(v)) if np.isfinite(v).any() else float("nan")

    ser = None
    if series:                                         # the series of the marked places; a place without measurements is left out
        ser = [np.array([at(series["cum"][j], r, c) for j in range(len(series["dates"]))]) for r, c in rc]
        keep = [i for i, y in enumerate(ser) if np.isfinite(y).mean() > 0.8]
        for i in sorted(set(range(len(pts))) - set(keep)):
            log(f"no measurement at {pts[i][0]} ({pts[i][1]:.3f}, {pts[i][2]:.3f}): left out of the chart")
        pts, rc, ser = [pts[i] for i in keep], [rc[i] for i in keep], [ser[i] for i in keep]
    area = lambda m: float((m.sum(1) * (g["dy"] * s1.KM_LAT) * (g["dx"] * 111.320 * np.cos(np.radians(g["lat"])))).sum())  # noqa: E731
    nums = dict(source=source, frame=frame, sense=sense, period=period, fastest_mm_yr=round(fastest, 1), fastest_lat=round(pts[0][1], 4), fastest_lon=round(pts[0][2], 4),
                faster_than_50_km2=round(area(r_in < -50), 1), faster_than_100_km2=round(area(r_in < -100), 1), measured_km2=round(area(np.isfinite(r_in)), 1),
                cell_m=g["cell_m"], vmax=vm, points=[dict(name=nm, lat=round(la, 4), lon=round(lo, 4), rate_mm_yr=round(at(rate, r, c), 1)) for (nm, la, lo), (r, c) in zip(pts, rc)])
    if ch:
        nums.update(pairs_used=len(ch["pairs_used"]), pairs_refused=len(ch["pairs_refused"]), first_date=ch["dates"][0].isoformat(), last_date=ch["dates"][-1].isoformat(),
                    reference=list(ch["reference"]) if ch["reference"] else "the most coherent tenth of the map", vertical=bool(vertical))
        for q, (r, c) in zip(nums["points"], rc):
            q["total_mm"] = round(at(series["cum"][-1], r, c), 1)
    place = where["label"] if where["kind"] != "box" else (where.get("country") or where["label"])
    title = title or f"{place}: how fast the ground moves"
    unit = "mm a year"
    sub = (f"{sense[0].upper() + sense[1:]}, {period}, from Sentinel-1 radar interferometry"
           + (f" (COMET LiCSAR frame {frame}, {len(ch['pairs_used'])} interferograms chained; no correction for the atmosphere)." if ch else " (published rate map).")
           + (" Measured against a reference area assumed still." if ch else " Values only where the ground sinks."))
    kicker = f"Ground motion from radar · {period}"
    cmap = th.cmap("div")
    c = SH.colours(th)
    base = (0.35 + 0.65 * shade)[..., None] * T.rgb(T.mix(th.land, th.bg, 0.25) if th.mood == "light" else T.mix(th.bg, "#ffffff", 0.34))

    def picture(field, scale_max) -> np.ndarray:
        """Colours of a field (mm/yr or mm) laid on the shaded relief: the stronger the movement, the more solid."""
        x = np.clip(np.nan_to_num(field, nan=0.0) / scale_max, -1, 1)
        col = cmap(0.5 + 0.5 * x)[..., :3]
        al = np.clip(np.abs(x) * 3.0, 0, 1) * 0.9 * np.isfinite(field)
        return (base * (1 - al[..., None]) + col * al[..., None] * (0.55 + 0.45 * shade[..., None])).astype("float32")

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = name or f"sar_motion_{preset or PL.plain(where['label']).replace(' ', '_')[:40]}"
    geo = [None]
    tot_max = nice_vmax(abs(np.nanpercentile(series["cum"][-1], 0.5)) * 0.9) if series else vm * 6
    cols = [th.accent] + [th.colour(i) for i in (0, 2, 1, 4)]

    def panels(s):
        def draw(fr):
            x, y, w, h = s.panels["key"]
            fr.colourbar(x + 4, y + 44, w - 8, cmap, -vm, vm, [-vm, -vm / 2, 0, vm / 2, vm], f"{sense.split(' (')[0].capitalize()}, {unit}", fmt="{:+g}", size=18)
            down, up = ("away from the satellite (sinking)", "towards it (rising)") if not vertical and source == "licsar" else ("sinking", "rising")
            ar = dict(arrowstyle="-|>", color=th.muted, lw=1.6, mutation_scale=14 * s.scale)
            fr.ax.annotate("", xy=(x + 4, y + 122), xytext=(x + 30, y + 122), arrowprops=ar, zorder=20)       # (drawn arrows: the fonts lack the arrow glyphs)
            fr.ax.annotate("", xy=(x + w - 4, y + 122), xytext=(x + w - 30, y + 122), arrowprops=ar, zorder=20)
            fr.text(x + 38, y + 122, down, 17, colour=th.muted)
            fr.text(x + w - 38, y + 122, up, 17, colour=th.muted, ha="right")
        return draw

    def marks(s, fr):
        halo = "#000000" if th.mood == "dark" else "#ffffff"
        for i, (nm, la, lo) in enumerate(pts):
            px, py = s.xy(lo, la)
            fr.ax.scatter([px], [py], s=150, facecolors="none", edgecolors=halo, linewidths=4.0, zorder=14)
            fr.ax.scatter([px], [py], s=150, facecolors="none", edgecolors=cols[i], linewidths=2.2, zorder=15)
            fr.text(float(px) + 13, float(py) - 10, str(i + 1), 20, role="bold", colour=cols[i], halo=halo, zorder=15)
        if ch and ch["reference"]:
            px, py = s.xy(ch["reference"][1], ch["reference"][0])
            fr.ax.scatter([px], [py], s=120, marker="s", facecolors="none", edgecolors=th.ink, linewidths=1.8, zorder=15)
            fr.text(float(px) + 12, float(py) + 6, "reference", 17, colour=th.ink, halo=halo, zorder=15)

    def moving(s, fr, t: float = 1.0, caption=None, final=True):
        x, y, w, h = s.panels["big"]
        if final:
            fr.fit_text(x, y + 88, f"{fastest:+.0f} mm a year", 92, w, role="num", colour=cmap(0.04)[:3] if fastest < 0 else cmap(0.96)[:3])
            fr.text(x + 2, y + 124, f"at the fastest-sinking place of the map ({abs(fastest) / 10:.0f} cm a year);", 20, colour=th.muted)
            fr.text(x + 2, y + 150, f"{nums['faster_than_50_km2']:,.0f} km² sink faster than 5 cm a year", 20, colour=th.muted)
        else:
            k = min(len(series["dates"]) - 1, int(t * (len(series["dates"]) - 1) + 1e-6))
            fr.fit_text(x, y + 88, series["dates"][k].strftime("%b %Y"), 92, w, role="num", colour=th.accent)
            fr.text(x + 2, y + 124, f"movement added up since {series['dates'][0].strftime('%b %Y')}", 20, colour=th.muted)
        rx, ry, rw, rh = s.panels["chart"]
        if chart == "series" and series:
            fr.text(rx, ry + 18, "MOVEMENT OF THE MARKED PLACES, mm", 20, role="bold", colour=th.muted)
            ax = fr.inset((rx + 58, ry + 40, rw - 66, rh - 126))
            yrs = series["years"]
            lo_ = min([0.0] + [float(np.nanmin(y)) for y in ser])
            hi_ = max([5.0] + [float(np.nanmax(y)) for y in ser])
            upto = max(2, int(round(t * (len(yrs) - 1))) + 1)
            t0 = series["dates"][0].year + (series["dates"][0].timetuple().tm_yday - 1) / 365.25
            for i, yv in enumerate(ser):
                ax.plot(yrs[:upto] + t0, yv[:upto], color=cols[i], lw=2.2 * s.scale, solid_capstyle="round")
                ax.scatter([yrs[upto - 1] + t0], [yv[upto - 1]], s=30 * s.scale, color=cols[i], zorder=5)
            x0 = series["dates"][0].year + (series["dates"][0].timetuple().tm_yday - 1) / 365.25
            ax.set_xlim(x0 - 0.02, x0 + yrs[-1] + 0.05)
            ax.set_ylim(lo_ * 1.08 - 2, hi_ + 4)
            ax.axhline(0, color=th.muted, lw=0.8)
            ax.tick_params(colors=th.muted, labelsize=13 * 0.72 * 1.35, length=3)
            for lb in ax.get_xticklabels() + ax.get_yticklabels():
                lb.set_fontproperties(th.font("body"))
                lb.set_fontsize(17 * 0.72)
                lb.set_color(th.muted)
            ax.xaxis.set_major_locator(__import__("matplotlib.ticker", fromlist=["x"]).MaxNLocator(5, integer=True))
            ax.xaxis.set_major_formatter(__import__("matplotlib.ticker", fromlist=["x"]).FormatStrFormatter("%d"))
            for sp in ax.spines.values():
                sp.set_visible(False)
            ax.grid(axis="y", color=th.muted, alpha=0.25, lw=0.6)
            ncol = 1 if len(pts) <= 2 else 2 if len(pts) <= 4 else 3        # (wide columns when there are few places)
            for i, (nm, _la, _lo) in enumerate(pts):
                yy = ry + rh - 44 + (i % 2) * 24
                xx = rx + (i // 2) * (rw / ncol)
                fr.text(xx, yy, f"{i + 1}", 18, role="bold", colour=cols[i])
                fr.fit_text(xx + 16, yy, f"{nm}" + (f": {nums['points'][i].get('total_mm', 0):+.0f} mm" if final else ""), 16.5, rw / ncol - 22, colour=th.ink)
        else:
            fr.text(rx, ry + 18, f"RATE ALONG A WEST-EAST LINE THROUGH PLACE 1, {unit}", 19, role="bold", colour=th.muted)
            ax = fr.inset((rx + 58, ry + 40, rw - 66, rh - 70))
            prof = np.array([np.nanmedian(rate[max(0, iy - 2):iy + 3, j]) if np.isfinite(rate[max(0, iy - 2):iy + 3, j]).any() else np.nan for j in range(rate.shape[1])])
            km = (g["lon"] - g["lon"][0]) * 111.320 * math.cos(math.radians(float(g["lat"][iy])))
            n_show = max(2, int(t * len(km)))
            ax.fill_between(km[:n_show], 0, np.nan_to_num(prof[:n_show], nan=0.0), color=cmap(0.1)[:3], alpha=0.35, lw=0)
            ax.plot(km[:n_show], prof[:n_show], color=cmap(0.04)[:3], lw=2.0 * s.scale)
            ax.axhline(0, color=th.muted, lw=0.8)
            ax.set_xlim(0, km[-1])
            ax.set_ylim(min(-10.0, np.nanmin(prof) * 1.1), max(5.0, np.nanmax(np.nan_to_num(prof, nan=0.0)) * 1.1 + 2))
            for lb in ax.get_xticklabels() + ax.get_yticklabels():
                lb.set_fontproperties(th.font("body"))
                lb.set_fontsize(17 * 0.72)
                lb.set_color(th.muted)
            ax.tick_params(colors=th.muted, length=3)
            for sp in ax.spines.values():
                sp.set_visible(False)
            ax.grid(axis="y", color=th.muted, alpha=0.25, lw=0.6)
            fr.text(rx + rw, ry + rh - 4, "km from the west edge of the map", 16.5, colour=th.muted, ha="right")
        marks(s, fr)
        if caption:
            __import__("gismaps.sar.floods", fromlist=["x"]).chip(s, fr, caption)

    names_ = []

    def sheet_at(scale):
        s = SH.Sheet(where, g, th, orientation, scale, title, sub, kicker, creds, author, boundaries, names_, cache=cache, log=log, geo=geo[0])
        geo[0] = s.geo
        for _nm, la, lo in pts:                       # (place names keep clear of the marked places and their numbers)
            px, py = s.xy(lo, la)
            s.keep_out.append((float(px) - 12, float(py) - 26, float(px) + 34, float(py) + 12))
        if ch and ch["reference"]:
            px, py = s.xy(ch["reference"][1], ch["reference"][0])
            s.keep_out.append((float(px) - 12, float(py) - 12, float(px) + 112, float(py) + 20))
        s.static(panels(s))
        return s

    res = dict(numbers=nums, where={k: v for k, v in where.items() if k != "shape"}, data=dict(grid=g, rate=rate, series=series, chain=ch))
    sh = None
    if "poster" in outputs:
        sh = sheet_at(1.0 if fast else 2.0)
        fr = sh.frame_on(sh.compose(picture(rate, vm)))
        moving(sh, fr, 1.0)
        res["poster"] = fr.save(out_dir / f"{stem}.png")
        log(f"poster: {res['poster']}")
    if "video" in outputs or "gif" in outputs:
        quick = fast or "video" not in outputs          # (a GIF alone is made from the quick film: it is 640 pixels wide anyway)
        sf = 0.5 if quick else 1.0
        if sh is None or sh.scale != sf:
            sh = sheet_at(sf)
        fps = 15 if quick else 30
        mp4 = out_dir / f"{stem}.mp4"
        first = sh.compose(picture(np.where(np.isfinite(rate), 0.0, np.nan), vm))
        film = MK.Film(mp4, first.shape[1::-1], fps=fps, crf=22 if quick else 19)

        def emit(pg, t, cap, final, repeat=1):
            fr = sh.frame_on(pg)
            moving(sh, fr, t, cap, final)
            film.add(fr.image(), repeat)
            fr.close()

        n = int(11.0 * fps)
        if series:
            yrs = series["years"]
            for i in range(n):
                t = (i + 1) / n
                pos = t * (len(yrs) - 1)
                k0 = min(len(yrs) - 2, int(pos))
                f = pos - k0
                field = series["cum"][k0] * (1 - f) + series["cum"][k0 + 1] * f
                emit(sh.compose(picture(field, tot_max)), t, f"MOVEMENT ADDED UP · colours end at ±{tot_max:g} mm", False)
            emit(sh.compose(picture(series["cum"][-1], tot_max)), 1.0, f"MOVEMENT ADDED UP · colours end at ±{tot_max:g} mm", False, int(1.5 * fps))
        else:
            for i in range(n):
                t = (i + 1) / n
                yr = 2014 + 6 * t
                emit(sh.compose(picture(rate * 6 * t, vm * 6)), t, f"IF THE 2014–2020 RATE HOLDS: added up to {yr:.0f} · colours end at ±{vm * 6 / 10:g} cm", True)
        emit(sh.compose(picture(rate, vm)), 1.0, f"THE RATE · {unit}", True, int(4.0 * fps))
        film.close()
        log(f"film: {mp4} ({film.seconds:.1f} s)")
        if "gif" in outputs:
            res["gif"] = MK.gif_from(mp4, out_dir / f"{stem}.gif", max_mb=5.0, width=640, fps=8)
        if "video" in outputs:
            res["video"] = mp4
        else:
            mp4.unlink()
    if sh is None:
        sh = sheet_at(0.5)
    creds = sh.credits_
    if "page" in outputs:
        from . import web

        x = np.clip(np.nan_to_num(rate, nan=0.0) / vm, -1, 1)
        L = [web.layer(f"Rate, {unit} (colours end at ±{vm:g})", cmap(0.5 + 0.5 * x)[..., :3], np.clip(np.abs(x) * 3, 0, 1) * np.isfinite(rate), g["box"])]
        res["page"] = web.write(out_dir / f"{stem}.html", title, sub, g["box"], L, th, big=f"{fastest:+.0f} mm a year", big_sub="at the fastest-sinking place of the map",
                                lines=[ln for lev in ("admin2", "admin1", "country") for ln in sh.geo["lines"].get(lev, [])],
                                rows=[(q["name"], f"{q['lat']:.4f}, {q['lon']:.4f}", f"{q['rate_mm_yr']:+.0f}") for q in nums["points"]], head=("Place", "Latitude, longitude", f"Rate, {unit}"),
                                credits=creds, author=author, story=story, fallback=Path(res["poster"]).name if "poster" in res else None,
                                points=[dict(lat=q["lat"], lon=q["lon"], text=f"{q['name']}: {q['rate_mm_yr']:+.0f} {unit}") for q in nums["points"]])
    params = dict(preset=preset, country=country, region=region, lat=lat, lon=lon, radius_km=where.get("radius_km"), box=[round(float(v), 4) for v in box] if box is not None else None,
                  source=source, frame=frame, years=list(years) if isinstance(years, (list, tuple)) else years, pairs=pairs, reference=list(reference) if reference else None,
                  points=[list(p) for p in points] if points else None, vertical=bool(vertical), vmax=vmax, theme=th.name, background=background, palette=palette, chart=chart, icon=icon,
                  boundaries=boundaries, orientation=orientation, outputs=list(outputs), fast=bool(fast), author=author, name=name, data=data)
    cmd = ["python -m gismaps.sar motion"]
    if preset:
        cmd.append(f"--preset {preset}")
        if source == "licsar" and f"{years[0]}-{years[-1]}" != str(P.get("years", "")):
            cmd.append(f"--years {years[0]}-{years[-1]}")        # (other years than the preset's own, e.g. the newest data)
    else:
        cmd.append(f"--lat {lat:g} --lon {lon:g} --radius-km {where['radius_km']:g}" if lat is not None else (f'--country "{country}"' + (f' --region "{region}"' if region else "")) if country
                   else "--box " + ",".join(f"{v:g}" for v in box))
        cmd.append(f"--source {source}")
        if source == "licsar":
            cmd.append(f"--frame {frame} --years {years[0]}-{years[-1]}")
    if th.name != P.get("theme", "classic_dark"):
        cmd.append(f"--theme {th.name}")
    if chart != P.get("chart", "series" if source == "licsar" else "profile"):
        cmd.append(f"--chart {chart}")
    cmd.append("--outputs " + ",".join(outputs))
    if not fast:
        cmd.append("--full")
    if author is None:
        cmd.append("--no-author")
    elif author != credit.AUTHOR:
        cmd.append(f'--author "{author}"')
    if name:
        cmd.append(f"--name {name}")
    res["command"] = " ".join(cmd)
    res["credits"] = creds
    record = dict(explorer="sar_motion", title=title, subtitle=sub, story=story, facts=facts, command=res["command"], parameters=params,
                  data_version=dict(mode=data, run_date=dt.date.today().isoformat(), period=period,
                                    product=(f"LiCSAR frame {frame}, store listing of {dt.date.today().isoformat()}" if ch else "Iran subsidence map v1.0.0 (the only published version)")),
                  place=dict(label=where["label"], kind=where["kind"], box=[round(v, 5) for v in where["box"]], centre=[round(v, 5) for v in where["centre"]], countries=where.get("isos", [])),
                  data=(dict(product="COMET LiCSAR unwrapped Sentinel-1 interferograms", frame=frame, store=LICSAR, pairs=ch["pairs_used"], refused=ch["pairs_refused"],
                             cite="Lazecký et al. (2020), Remote Sensing 12(15), 2430, doi:10.3390/rs12152430", licence="derived work of Copernicus Sentinel data; credit line as printed")
                        if ch else dict(product="InSAR-based land subsidence map of Iran 2014-2020 v1.0.0", doi="10.5281/zenodo.10815578", licence="CC BY 4.0",
                                        cite="Haghshenas Haghighi & Motagh (2024), Science Advances 10(19), eadk3039, doi:10.1126/sciadv.adk3039")),
                  method=(["Chain of interferograms from date to date (hops of about the period divided by the number of pairs).",
                           "Reference: median phase of the reference area taken off each interferogram.",
                           f"Phase to millimetres: {RAD_TO_MM:.4f} mm per radian (wavelength {radar.WAVELENGTH_MM:.3f} mm; positive = towards the satellite).",
                           "Hops added up; a hop missing in a cell is bridged at the cell's mean rate; cells with more than 15 % of hops missing are blank.",
                           "Rate: straight-line fit through the added-up series of each cell.", "No correction for the atmosphere; no check of unwrapping errors."]
                          if ch else ["The published rate (cm/yr, sinking positive) read over the box and written as mm/yr with sinking negative."]),
                  numbers=nums, credits=creds, author=credit.author_line(author), files={k: Path(res[k]).name for k in ("poster", "gif", "video", "page") if k in res})
    res["json"] = out_dir / f"{stem}.json"
    res["json"].write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    res["record"] = record
    return res


def code(**choices) -> str:
    keep = {k: v for k, v in choices.items() if v not in (None, "", False) or k == "author"}
    rows = [f"    {k}={v!r}," for k, v in keep.items()]
    return "from gismaps.sar import insar\n\nmade = insar.make(\n" + "\n".join(rows) + "\n)\nprint(made[\"command\"])"
