"""gismaps.landcover.sources: where the land-cover maps come from, and how one year is read onto a grid.

=================  =====================================  ==========  ===========  =====================================
key                product                                cell        years        routes
=================  =====================================  ==========  ===========  =====================================
``esri``           Esri | Impact Observatory 10 m annual  10 m        2017-latest  "gee" (all years) · "stac" (2017-2023,
                   land use / land cover (9 classes)                               Planetary Computer, no key)
``worldcover``     ESA WorldCover (11 classes)            10 m        2020, 2021   "stac" (Planetary Computer, no key)
``dynamicworld``   Google Dynamic World V1 (9 classes;    10 m        2015-now     "gee" only (the most common class of
                   near real time)                                                 the year's pictures)
``modis``          MODIS MCD12Q1 v6.1, IGBP classes       500 m       2001-latest  "gee" only
``cci``            ESA CCI Land Cover (LCCS classes)      300 m       1992-2020    "stac" (Planetary Computer, no key)
=================  =====================================  ==========  ===========  =====================================

``route="auto"`` uses Google Earth Engine when a cloud project is set (``project=`` or the environment variable
``GOOGLE_CLOUD_PROJECT``) and it starts, else the no-key route. The newest year is asked at run time ("latest").

Each product is read as a small window straight from the cloud files (Cloud-Optimised GeoTIFFs read through their
overviews, or a single Earth Engine request with the exact grid) and translated to the eight common classes of
``gismaps.landcover.classes``. Areas are counted on the map grid, whose cells are larger than the product's cells
when the map is large: a 10 m product on a 60 m grid keeps the class of the 10 m cell nearest each grid centre
(GEE) or the most common class of the 10 m cells inside it (no-key route).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np

from . import classes as K

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
UA = "gismaps-tutorials/0.1"
GDAL_ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_USERAGENT=UA, GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2",
                CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.tiff,.TIF,.nc")
PLACEHOLDERS = ("", "your-gcp-project", "your-project-id", "my-project")

SOURCES = {
    "esri": dict(
        title="Esri | Impact Observatory annual land use / land cover", cell_m=10, first=2017,
        stac=dict(collection="io-lulc-annual-v02", asset="data", last=2023),
        gee=dict(collection="projects/sat-io/open-datasets/landcover/ESRI_Global-LULC_10m_TS", band="b1"),
        credit="Land cover: Esri | Impact Observatory 10 m annual land use/land cover (Karra et al. 2021), CC BY 4.0",
        licence="CC BY 4.0", url="https://livingatlas.arcgis.com/landcoverexplorer"),
    "worldcover": dict(
        title="ESA WorldCover", cell_m=10, first=2020,
        stac=dict(collection="esa-worldcover", asset="map", last=2021),
        credit="Land cover: © ESA WorldCover project {year} / Contains modified Copernicus Sentinel data ({year}) processed by ESA WorldCover consortium, CC BY 4.0",
        licence="CC BY 4.0", url="https://esa-worldcover.org"),
    "dynamicworld": dict(
        title="Google Dynamic World V1", cell_m=10, first=2016,
        gee=dict(collection="GOOGLE/DYNAMICWORLD/V1", band="label"),
        credit="Land cover: Dynamic World V1 (Brown et al. 2022), produced by Google and the World Resources Institute, CC BY 4.0; contains modified Copernicus Sentinel data",
        licence="CC BY 4.0", url="https://dynamicworld.app"),
    "modis": dict(
        title="MODIS MCD12Q1 v6.1 (IGBP)", cell_m=500, first=2001,
        gee=dict(collection="MODIS/061/MCD12Q1", band="LC_Type1"),
        credit="Land cover: MODIS MCD12Q1 v6.1, NASA LP DAAC (Friedl and Sulla-Menashe 2022), IGBP classes",
        licence="NASA open data (no restrictions)", url="https://doi.org/10.5067/MODIS/MCD12Q1.061"),
    "cci": dict(
        title="ESA CCI Land Cover", cell_m=300, first=1992,
        stac=dict(collection="esa-cci-lc", asset="lccs_class", last=2020),
        credit="Land cover: ESA Climate Change Initiative Land Cover / Copernicus Climate Change Service (1992-2020), via Microsoft Planetary Computer",
        licence="ESA CCI / C3S licence (free use with citation)", url="https://www.esa-landcover-cci.org"),
}


# ------------------------------------------------------------------------------------------------------------- routes
def project_id(project=None) -> str | None:
    """The Earth Engine cloud project: the argument, else GOOGLE_CLOUD_PROJECT / EARTHENGINE_PROJECT; None if unset."""
    for p in (project, os.environ.get("GOOGLE_CLOUD_PROJECT"), os.environ.get("EARTHENGINE_PROJECT")):
        if p and str(p).strip().lower() not in PLACEHOLDERS:
            return str(p).strip()
    return None


_EE = {"project": None}


def ee_init(project=None):
    """Start Earth Engine with a project, or stop with a message that says what to do."""
    pid = project_id(project)
    if not pid:
        raise RuntimeError('no Earth Engine project: set PROJECT_ID = "<your project id>" in the settings cell (or the environment variable GOOGLE_CLOUD_PROJECT)')
    try:
        import ee
    except ImportError as e:
        raise RuntimeError("the Earth Engine route needs: pip install earthengine-api") from e
    if _EE["project"] != pid:
        try:
            ee.Initialize(project=pid)
            ee.Number(1).getInfo()
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"Earth Engine did not start ({str(e)[:200]}). Run ee.Authenticate() once, and check that the project is registered "
                               "for Earth Engine at https://console.cloud.google.com/earth-engine") from e
        _EE["project"] = pid
    return ee


def pick_route(source: str, route: str = "auto", project=None, log=print) -> str:
    """ "gee" or "stac": what ``route`` means for this product, here and now."""
    if source not in SOURCES:
        raise ValueError(f"source must be one of {', '.join(SOURCES)} (got {source!r})")
    S = SOURCES[source]
    route = (route or "auto").lower()
    if route in ("pc", "planetary_computer", "nokey", "no-key"):
        route = "stac"
    if route not in ("auto", "gee", "stac"):
        raise ValueError(f"route must be \"auto\", \"gee\" or \"stac\" (got {route!r})")
    if route == "stac":
        if "stac" not in S:
            raise ValueError(f"{S['title']} is only in Google Earth Engine: use route=\"gee\" (free project needed), or source=\"esri\" / \"cci\" / \"worldcover\" without a key")
        return "stac"
    if "gee" not in S:
        if route == "gee":
            log(f"{S['title']} is read without Earth Engine (the no-key route)")
        return "stac"
    try:
        ee_init(project)
        return "gee"
    except Exception as e:  # noqa: BLE001
        if route == "gee" or "stac" not in S:
            raise RuntimeError(f"{S['title']} needs Google Earth Engine here: {e}") from e
        log(f"Earth Engine is not available ({str(e)[:120]}); using the no-key route (Planetary Computer)")
        return "stac"


def _client():
    import pystac_client

    return pystac_client.Client.open(STAC, headers={"User-Agent": UA})


def _sign(item):
    import planetary_computer as pc

    return pc.sign(item)


# -------------------------------------------------------------------------------------------------------------- years
def years(source: str, box, route: str = "auto", project=None, log=print) -> list[int]:
    """The years of a product over a box, asked now (so "latest" is always the newest the archive holds)."""
    route = pick_route(source, route, project, log)
    S = SOURCES[source]
    if route == "stac":
        items = list(_client().search(collections=[S["stac"]["collection"]], bbox=list(box), max_items=500).items())
        ys = sorted({int(str(it.properties.get("start_datetime") or it.datetime)[:4]) for it in items})
        return ys
    ee = ee_init(project)
    w, s, e, n = box
    col = ee.ImageCollection(S["gee"]["collection"]).filterBounds(ee.Geometry.Rectangle([w, s, e, n], None, False))
    if source == "dynamicworld":
        today = dt.date.today()
        last = col.filterDate(f"{today.year - 1}-01-01", today.isoformat()).aggregate_max("system:time_start").getInfo()
        lasty = dt.datetime.fromtimestamp(last / 1000, dt.timezone.utc).year if last else today.year - 1
        complete = lasty - 1 if (lasty == today.year) else lasty                          # (a year counts when it is over)
        return list(range(S["first"], complete + 1))
    ts = col.aggregate_array("system:time_start").getInfo()
    return sorted({dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).year for t in ts})


def latest(source: str, box, route: str = "auto", project=None, log=print) -> int:
    ys = years(source, box, route, project, log)
    if not ys:
        raise RuntimeError(f"no {SOURCES[source]['title']} map covers this place")
    return ys[-1]


def resolve_years(source: str, box, want, route="auto", project=None, log=print) -> list[int]:
    """Years asked for -> years the product has. ``want``: "latest", an int, "2017-latest", "2017-2024", "2017,2020,latest",
    or "all". Years the product does not have are dropped with a message (never silently replaced)."""
    have = years(source, box, route, project, log)
    if not have:
        raise RuntimeError(f"no {SOURCES[source]['title']} map covers this place")
    last = have[-1]
    if want in (None, "", "latest"):
        return [last]
    if isinstance(want, int):
        want = [want]
    if isinstance(want, str):
        txt = want.replace(" ", "").lower()
        if txt == "all":
            return have
        out = []
        for part in txt.split(","):
            step = 1
            if "/" in part:
                part, st = part.split("/", 1)
                step = max(1, int(st))
            if "-" in part[1:]:
                a, b = part.split("-", 1)
                a = last if a == "latest" else int(a)
                b = last if b == "latest" else int(b)
                span = [y for y in have if a <= y <= b]
                pick = span[::step]
                if span and pick[-1] != span[-1]:
                    pick.append(span[-1])                  # (the last year is always kept)
                out += pick
            else:
                out.append(last if part == "latest" else int(part))
        want = out
    want = sorted(dict.fromkeys(int(y) for y in want))
    miss = [y for y in want if y not in have]
    if miss:
        log(f"{SOURCES[source]['title']} has no map for {', '.join(map(str, miss))} here; it has {have[0]}-{have[-1]}")
    got = [y for y in want if y in have]
    if not got:
        raise ValueError(f"{SOURCES[source]['title']} has none of the years {want} here; it has {', '.join(map(str, have))}")
    return got


# -------------------------------------------------------------------------------------------------------------- read
def cache_dir(cache=None) -> Path:
    p = Path(cache) if cache else Path("gismaps_cache") / "landcover"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _key(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _read_onto(href: str, g: dict, resampling: str = "mode") -> np.ndarray:
    """One cloud GeoTIFF warped onto the grid (float32, NaN = no data), through the overview just finer than the grid."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.vrt import WarpedVRT

    ny, nx = g["shape"]
    with rasterio.open(href) as ds:
        res = abs(ds.res[0]) * (111320.0 if ds.crs and ds.crs.is_geographic else 1.0)
        level = None
        for k, f in enumerate(ds.overviews(1)):
            if res * f <= g["cell_m"] * 0.5:
                level = k
    with rasterio.open(href, **({} if level is None else {"overview_level": level})) as ds:
        nd = ds.nodata
        with WarpedVRT(ds, crs="EPSG:4326", transform=g["transform"], width=nx, height=ny, resampling=getattr(Resampling, resampling),
                       src_nodata=nd, nodata=255 if nd is None else nd) as v:
            a = v.read(1).astype("float32")
            vnd = v.nodata
    a[a == vnd] = np.nan
    if nd is not None:
        a[a == nd] = np.nan
    return a


def _read_stac(source: str, year: int, g: dict, log=print) -> np.ndarray:
    import rasterio

    S = SOURCES[source]["stac"]
    w, s, e, n = g["box"]
    items = [it for it in _client().search(collections=[S["collection"]], bbox=[w, s, e, n], datetime=f"{year}-01-01/{year}-12-31", max_items=200).items()
             if int(str(it.properties.get("start_datetime") or it.datetime)[:4]) == int(year)]
    if not items:
        raise RuntimeError(f"no {SOURCES[source]['title']} tile for {year} over this place")
    out = np.full(g["shape"], np.nan, "float32")
    with rasterio.Env(**GDAL_ENV):
        for it in items:
            href = _sign(it).assets[S["asset"]].href
            for attempt in range(3):
                try:
                    a = _read_onto(href, g, "mode" if g["cell_m"] > 1.5 * SOURCES[source]["cell_m"] else "nearest")
                    break
                except Exception as ex:  # noqa: BLE001
                    if attempt == 2:
                        raise RuntimeError(f"could not read {it.id} ({type(ex).__name__}: {str(ex)[:120]})") from ex
            out = np.where(np.isfinite(out), out, a)
    log(f"  read {source} {year}: {len(items)} tile{'s' if len(items) != 1 else ''}, {100 * np.isfinite(out).mean():.0f} % of the grid")
    return out


def _grid_request(g: dict, x0: int, y0: int, nx: int, ny: int) -> dict:
    w, s, e, n = g["box"]
    return {"dimensions": {"width": nx, "height": ny}, "crsCode": "EPSG:4326",
            "affineTransform": {"scaleX": g["dx"], "shearX": 0, "translateX": w + x0 * g["dx"], "shearY": 0, "scaleY": -g["dy"], "translateY": n - y0 * g["dy"]}}


def gee_image(source: str, year: int, box, project=None):
    """The server-side Earth Engine image of one year (product codes in one band named "code")."""
    ee = ee_init(project)
    S = SOURCES[source]["gee"]
    w, s, e, n = box
    rect = ee.Geometry.Rectangle([w, s, e, n], None, False)
    col = ee.ImageCollection(S["collection"]).filterBounds(rect).filterDate(f"{year}-01-01", f"{year + 1}-01-01")
    if source == "dynamicworld":
        img = col.select(S["band"]).reduce(ee.Reducer.mode())                 # the most common class of the year's pictures
    else:
        img = col.select(S["band"]).mosaic()
    return img.rename("code").toFloat()


def _read_gee(source: str, year: int, g: dict, project=None, tile: int = 1024, log=print) -> np.ndarray:
    ee = ee_init(project)
    img = gee_image(source, year, g["box"], project).unmask(-9999)
    ny, nx = g["shape"]
    out = np.full((ny, nx), np.nan, "float32")
    for y0 in range(0, ny, tile):
        for x0 in range(0, nx, tile):
            w, h = min(tile, nx - x0), min(tile, ny - y0)
            for attempt in range(3):
                try:
                    a = ee.data.computePixels({"expression": img, "fileFormat": "NUMPY_NDARRAY", "grid": _grid_request(g, x0, y0, w, h)})
                    break
                except Exception as ex:  # noqa: BLE001
                    if attempt == 2:
                        raise RuntimeError(f"Earth Engine could not send {source} {year} ({str(ex)[:160]})") from ex
            a = np.asarray(a["code"], "float32")
            a[a == -9999] = np.nan
            out[y0:y0 + h, x0:x0 + w] = a
    log(f"  read {source} {year} (Earth Engine): {100 * np.isfinite(out).mean():.0f} % of the grid")
    return out


def read(source: str, year: int, g: dict, route: str = "auto", project=None, cache=None, log=print) -> dict:
    """One year of a product on the grid: dict(codes (product codes, NaN = none), classes (common 0..7, -1 = none),
    source, year, route). Cached as a small file keyed by product, year, route and grid."""
    route = pick_route(source, route, project, log)
    f = cache_dir(cache) / f"lc_{source}_{year}_{route}_{_key([round(v, 6) for v in g['box']], g['shape'], g['cell_m'])}.npy"
    if f.exists():
        codes = np.load(f)
    else:
        codes = _read_stac(source, year, g, log) if route == "stac" else _read_gee(source, year, g, project, log=log)
        np.save(f, codes)
    return dict(codes=codes, classes=K.to_common(codes, source), source=source, year=int(year), route=route)


def credit(source: str, years_used, route: str) -> str:
    c = SOURCES[source]["credit"]
    ys = sorted(set(int(y) for y in years_used))
    c = c.replace("{year}", str(ys[-1]))
    span = f"{ys[0]}" if len(ys) == 1 else f"{ys[0]}–{ys[-1]}"
    return f"{c} ({span}" + ("; read through Google Earth Engine)" if route == "gee" else "; read from Microsoft Planetary Computer)")


def suggest_cell(source: str, box, fast: bool = True) -> float:
    """A sensible grid cell for a box: never finer than the product, at most ~0.7 (quick) or ~2.4 (full) million cells."""
    from ..compare.places import KM_LAT, km_lon

    w, s, e, n = box
    km2 = (e - w) * km_lon((s + n) / 2) * (n - s) * KM_LAT
    most = 0.7e6 if fast else 2.4e6
    return max(float(SOURCES[source]["cell_m"]), math.sqrt(km2 * 1e6 / most))
