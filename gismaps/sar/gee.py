"""gismaps.sar.gee: the Google Earth Engine route to the same Sentinel-1 pictures.

Earth Engine keeps the whole Sentinel-1 GRD archive (``COPERNICUS/S1_GRD``: calibrated, terrain-corrected sigma
nought in decibels, 10 m) and computes on Google's machines; only the small finished grid travels to you. This
module offers the same four functions as the no-key route (``gismaps.sar.s1``), so the rest of the explorer does not
care which route read the pictures:

``search`` · ``passes`` · ``read_pass`` · ``composite``

and what only Earth Engine has:

``gfd_events``     the event list of the Global Flood Database (Tellman et al. 2021; MODIS, 2000-2018)
``flood_image``    the whole flood recipe as one server-side image (for exports of large areas)
``export``         an export task to Google Drive with an exact grid (crs + crsTransform + dimensions)
``plan``           a dry run: what would be asked of Earth Engine, without contacting it

Needs: ``pip install earthengine-api``, a Google account, and a Google Cloud project registered for Earth Engine
(free for noncommercial use). The project id is given as ``project=`` or in the environment variable
``GOOGLE_CLOUD_PROJECT``; it is never written into a file by this code.
"""
from __future__ import annotations

import os

import numpy as np

from . import s1

S1 = "COPERNICUS/S1_GRD"
GFD = "GLOBAL_FLOOD_DB/MODIS_EVENTS/V1"
PLACEHOLDERS = ("", "your-gcp-project", "your-project-id", "my-project")
_STATE = {"project": None}


def project_id(project=None) -> str | None:
    """The cloud project to use: the argument, else ``GOOGLE_CLOUD_PROJECT`` / ``EARTHENGINE_PROJECT``; None when
    none is set (a placeholder such as "your-gcp-project" counts as not set)."""
    for p in (project, os.environ.get("GOOGLE_CLOUD_PROJECT"), os.environ.get("EARTHENGINE_PROJECT")):
        if p and str(p).strip().lower() not in PLACEHOLDERS:
            return str(p).strip()
    return None


def init(project=None):
    """Start Earth Engine with a project; a clear message when that is not possible."""
    pid = project_id(project)
    if not pid:
        raise RuntimeError('no Earth Engine project: set PROJECT_ID = "<your project id>" in the settings cell (or the environment variable GOOGLE_CLOUD_PROJECT)')
    try:
        import ee
    except ImportError as e:
        raise RuntimeError("the Earth Engine route needs: pip install earthengine-api") from e
    if _STATE["project"] != pid:
        try:
            ee.Initialize(project=pid)
            ee.Number(1).getInfo()
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"Earth Engine did not start ({str(e)[:200]}). Run ee.Authenticate() once, and check that the project is registered for "
                               "Earth Engine at https://console.cloud.google.com/earth-engine") from e
        _STATE["project"] = pid
    return ee


def _ee():
    import ee

    return ee


def _rect(box):
    w, s, e, n = box
    return _ee().Geometry.Rectangle([w, s, e, n], None, False)


# ---------------------------------------------------------------------------------------------------------- the scenes
def search(box, start: str, end: str, log=print) -> list[dict]:
    """The Sentinel-1 IW scenes over ``box`` between two dates, as ``gismaps.sar.s1.search`` returns them."""
    import datetime as dt

    import shapely.geometry as sg

    ee = _ee()
    end1 = (dt.date.fromisoformat(end) + dt.timedelta(days=1)).isoformat()                 # (filterDate leaves the end day out)
    col = (ee.ImageCollection(S1).filterBounds(_rect(box)).filterDate(start, end1).filter(ee.Filter.eq("instrumentMode", "IW")))
    feats = col.map(lambda i: ee.Feature(i.geometry().simplify(500), {"id": i.get("system:index"), "t": i.get("system:time_start"), "orbit": i.get("orbitProperties_pass"),
                                                                       "track": i.get("relativeOrbitNumber_start"), "platform": i.get("platform_number"),
                                                                       "pols": i.get("transmitterReceiverPolarisation")})).getInfo()["features"]
    out = []
    for f in feats:
        p = f["properties"]
        t = dt.datetime.fromtimestamp(p["t"] / 1000, dt.timezone.utc)
        out.append(dict(id=p["id"], time=t.strftime("%Y-%m-%dT%H:%M:%SZ"), date=t.strftime("%Y-%m-%d"), orbit=str(p["orbit"]).lower(), track=int(p["track"]),
                        platform=f"SENTINEL-1{p['platform']}", shape=sg.shape(f["geometry"]).buffer(0), pols=[str(q).upper() for q in p["pols"]], item=f"{S1}/{p['id']}"))
    out.sort(key=lambda s: s["time"])
    return out


passes = s1.passes


def _power(ids, pol: str):
    """The scenes of one pass as one image of linear power (10 ** (dB / 10)), ready to be averaged into larger cells."""
    ee = _ee()
    imgs = [ee.Image(i).select(pol) for i in ids]
    proj = imgs[0].projection()
    lin = ee.ImageCollection([ee.Image(10).pow(i.divide(10)).rename(pol) for i in imgs]).mosaic()
    return lin.setDefaultProjection(proj)


def _grid_request(g: dict, x0: int, y0: int, nx: int, ny: int) -> dict:
    w, s, e, n = g["box"]
    return {"dimensions": {"width": nx, "height": ny}, "crsCode": "EPSG:4326",
            "affineTransform": {"scaleX": g["dx"], "shearX": 0, "translateX": w + x0 * g["dx"], "shearY": 0, "scaleY": -g["dy"], "translateY": n - y0 * g["dy"]}}


def fetch(image, g: dict, band: str, tile: int = 1024) -> np.ndarray:
    """Bring one band of a server-side image onto the grid, in tiles (each request states the exact grid: the
    coordinate system, the affine transform and the dimensions; nothing is stretched to fit)."""
    ee = _ee()
    ny, nx = g["shape"]
    tile = max(64, min(int(tile), int(6000 * 10 / g["cell_m"])))          # (Earth Engine refuses to average more than about 10,000 x 10,000 fine cells per request)
    out = np.full((ny, nx), np.nan, "float32")
    for y0 in range(0, ny, tile):
        for x0 in range(0, nx, tile):
            w, h = min(tile, nx - x0), min(tile, ny - y0)
            a = ee.data.computePixels({"expression": image.select(band).toFloat().unmask(-9999), "fileFormat": "NUMPY_NDARRAY", "grid": _grid_request(g, x0, y0, w, h)})
            a = np.asarray(a[band], "float32")
            a[a == -9999] = np.nan
            out[y0:y0 + h, x0:x0 + w] = a
    return out


def _coarse(image, g: dict):
    """Mean power of the 10 m cells inside each grid cell (as the no-key route does by reading overviews)."""
    ee = _ee()
    if g["cell_m"] <= 15:
        return image
    return image.reduceResolution(ee.Reducer.mean(), maxPixels=min(65536, int((g["cell_m"] / 10) ** 2 * 4) + 16))


def read_pass(p: dict, g: dict, pol: str = "VV", cache=None, log=print) -> np.ndarray:
    """One pass on the grid as linear power (sigma nought); NaN outside the strip. Cached."""
    f = s1.cache_dir(cache) / f"gee_{p['date']}_{p['track']}_{pol}_{s1._key(s1._grid_key(g))}.npy"
    if f.exists():
        return np.load(f)
    out = fetch(_coarse(_power([s["item"] for s in p["scenes"]], pol), g), g, pol)
    out[~(out > 0)] = np.nan
    log(f"  Earth Engine: {p['date']} track {p['track']} {pol}: {100 * np.isfinite(out).mean():.0f} % of the grid")
    np.save(f, out)
    return out


def composite(ps: list[dict], g: dict, pol: str = "VV", how: str = "median", cache=None, log=print) -> np.ndarray:
    """The median power of several passes, computed on the server; one grid comes back."""
    ee = _ee()
    f = s1.cache_dir(cache) / f"gee_ref_{'_'.join(p['date'] for p in ps)}_{ps[0]['track']}_{pol}_{s1._key(s1._grid_key(g))}.npy"
    if f.exists():
        return np.load(f)
    col = ee.ImageCollection([_coarse(_power([s["item"] for s in p["scenes"]], pol), g) for p in ps])
    img = col.median() if how == "median" else col.mean()
    out = fetch(img, g, pol)
    out[~(out > 0)] = np.nan
    log(f"  Earth Engine: median of {len(ps)} passes")
    np.save(f, out)
    return out


# ----------------------------------------------------------------------------------- the recipe as one server-side image
def flood_image(box, before, after, pol: str = "VV", orbit: str | None = None, track: int | None = None, change_db: float = -3.0, threshold_db: float = -17.0,
                smooth_m: float = 50.0, water_months: int = 10, max_slope: float = 5.0, min_cells: int = 8):
    """The flood recipe as one Earth Engine image (band ``flood``: 1 = new water), after the UN-SPIDER recommended
    practice "Flood mapping and damage assessment using Sentinel-1 SAR data in Google Earth Engine", with a
    difference in decibels in place of its ratio:

    before / after medians of the same track -> focal mean of ``smooth_m`` metres (speckle) -> after below the
    threshold and at least ``change_db`` darker than before -> not permanent water (JRC seasonality) -> slope below
    ``max_slope`` (WWF HydroSHEDS void-filled DEM) -> groups of at least ``min_cells`` connected cells.

    Used for exports of areas too large to bring to the notebook as arrays; ``floods.make`` uses the array steps."""
    ee = _ee()
    region = _rect(box)
    col = ee.ImageCollection(S1).filterBounds(region).filter(ee.Filter.eq("instrumentMode", "IW")).filter(ee.Filter.listContains("transmitterReceiverPolarisation", pol)).select(pol)
    if orbit:
        col = col.filter(ee.Filter.eq("orbitProperties_pass", orbit.upper()))
    if track:
        col = col.filter(ee.Filter.eq("relativeOrbitNumber_start", int(track)))
    plus1 = lambda d: ee.Date(d).advance(1, "day")  # noqa: E731
    b = col.filterDate(before[0], plus1(before[1])).median().focal_mean(smooth_m, "circle", "meters")
    a = col.filterDate(after[0], plus1(after[1])).min().focal_mean(smooth_m, "circle", "meters")
    cand = a.lt(threshold_db).And(a.subtract(b).lt(change_db))
    season = ee.Image("JRC/GSW1_4/GlobalSurfaceWater").select("seasonality")
    cand = cand.where(season.gte(water_months), 0)
    slope = ee.Algorithms.Terrain(ee.Image("WWF/HydroSHEDS/03VFDEM")).select("slope")
    cand = cand.updateMask(slope.lt(max_slope))
    keep = cand.selfMask().connectedPixelCount(max(min_cells + 1, 9)).gte(min_cells)
    return cand.updateMask(keep).unmask(0).rename("flood").toByte().clip(region)


def plan(box, before, after, pol="VV", cell_m: float = 30.0, folder: str = "gismaps_sar", name: str = "flood") -> dict:
    """A dry run of ``export``: the exact request (collection, filters, grid) as a dictionary, without contacting
    Earth Engine. Useful to read before the first real run, and in tests."""
    g = s1.grid(box, cell_m=cell_m)
    w, s, e, n = g["box"]
    return dict(collection=S1, filters=dict(instrumentMode="IW", polarisation=pol, bounds=[w, s, e, n], before=list(before), after=list(after)),
                export=dict(description=name, folder=folder, fileNamePrefix=name, crs="EPSG:4326", crsTransform=[g["dx"], 0, w, 0, -g["dy"], n],
                            dimensions=f"{g['shape'][1]}x{g['shape'][0]}", maxPixels=int(1e10), fileFormat="GeoTIFF"),
                cells=int(g["shape"][0] * g["shape"][1]), cell_m=cell_m)


def export(image, box, cell_m: float = 30.0, folder: str = "gismaps_sar", name: str = "flood", start: bool = True):
    """An export of an image to Google Drive on an exact grid: ``crs`` + ``crsTransform`` + ``dimensions`` (no
    ``region=`` and ``scale=``, which let Earth Engine choose the cell edges). Returns the task (started unless
    ``start=False``). The file ``<folder>/<name>.tif`` appears in Drive when the task is done (minutes)."""
    ee = _ee()
    p = plan(box, ("", ""), ("", ""), cell_m=cell_m, folder=folder, name=name)["export"]
    task = ee.batch.Export.image.toDrive(image=image, description=p["description"], folder=p["folder"], fileNamePrefix=p["fileNamePrefix"], crs=p["crs"],
                                         crsTransform=p["crsTransform"], dimensions=p["dimensions"], maxPixels=p["maxPixels"], fileFormat="GeoTIFF")
    if start:
        task.start()
    return task


# --------------------------------------------------------------------------------------------- the Global Flood Database
def gfd_events(country: str | None = None, years=None, box=None) -> list[dict]:
    """The events of the Global Flood Database (Tellman et al. 2021, Nature 596, 80-86; MODIS, 2000-2018; CC BY-NC 4.0)
    as catalogue rows. ``country`` is matched in the list of affected countries of each event."""
    import datetime as dt

    ee = _ee()
    col = ee.ImageCollection(GFD)
    if box is not None:
        col = col.filterBounds(_rect(box))
    if years:
        col = col.filterDate(f"{int(years[0])}-01-01", f"{int(years[-1]) + 1}-01-01")
    rows = col.map(lambda i: ee.Feature(None, {"id": i.get("id"), "began": i.date().format("YYYY-MM-dd"), "ended": ee.Date(i.get("system:time_end")).format("YYYY-MM-dd"), "countries": i.get("countries"), "cause": i.get("dfo_main_cause"),
                                               "dead": i.get("dfo_dead"), "displaced": i.get("dfo_displaced"), "lon": i.get("dfo_centroid_x"), "lat": i.get("dfo_centroid_y"),
                                               "severity": i.get("dfo_severity")})).getInfo()["features"]
    out = []
    for f in rows:
        p = f["properties"]
        if country and country.lower() not in str(p.get("countries", "")).lower():
            continue
        out.append(dict(id=f"GFD:{p['id']}", source="GFD", name=f"Flood in {str(p.get('countries', '')).split(',')[0].strip()}", country=str(p.get("countries", "")), iso3="",
                        start=str(p["began"])[:10], end=str(p["ended"])[:10], lat=p.get("lat"), lon=p.get("lon"), box=None, deaths=p.get("dead"), displaced=p.get("displaced"),
                        area_km2=None, severity=p.get("severity"), cause=p.get("cause"), url="https://global-flood-database.cloudtostreet.ai/"))
    out.sort(key=lambda r: r["start"])
    return out
