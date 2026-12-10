"""gismaps.compare.places: where a comparison map is, and the grid it is drawn on.

``locate(...)`` turns "a country", "a region of a country", "a point and a radius" or "a box" into a dictionary:

    box      (west, south, east, north) of the map, already in the shape of the map rectangle
    shape    the outline inside which areas are counted (shapely, lon/lat), or None = the whole box
    kind     "circle", "region", "country" or "box"
    label    a short name for titles ("Dhaka, Bangladesh"; "25 km round 33.45° N, 112.07° W")
    isos     ISO codes of the countries in the box (district lines and names)
    centre   (lat, lon)

``grid(box, ...)`` is a latitude-longitude grid whose cells are square on the ground. Names come from Natural Earth
(countries) and geoBoundaries (regions and districts) through ``gismaps.boundaries`` and ``gismaps.placenames``.
"""
from __future__ import annotations

import math
import unicodedata

import numpy as np

from .. import boundaries as B

KM_LAT = 110.574                                        # km in one degree of latitude
MAP_ASPECT = 1216 / 748                                 # the map rectangle of a landscape page


def km_lon(lat: float) -> float:
    """km in one degree of longitude at a latitude."""
    return 111.320 * math.cos(math.radians(lat))


def plain(text: str) -> str:
    """Lower case without accents, for comparing names ("Rondônia" -> "rondonia")."""
    t = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in t if not unicodedata.combining(c)).lower().strip()


def fit_box(bounds, aspect: float, margin: float = 0.06) -> tuple:
    """The smallest box of width : height = ``aspect`` (on the ground, in km) that holds ``bounds`` with a margin."""
    w, s, e, n = bounds
    lat0, lon0 = (s + n) / 2, (w + e) / 2
    wk = (e - w) * km_lon(lat0) * (1 + 2 * margin)
    hk = (n - s) * KM_LAT * (1 + 2 * margin)
    if wk / hk < aspect:
        wk = hk * aspect
    else:
        hk = wk / aspect
    dx, dy = wk / 2 / km_lon(lat0), hk / 2 / KM_LAT
    return (lon0 - dx, lat0 - dy, lon0 + dx, lat0 + dy)


def circle(lat: float, lon: float, radius_km: float, n: int = 180):
    """A circle on the ground as a shapely polygon in lon/lat."""
    import shapely

    a = [2 * math.pi * i / n for i in range(n)]
    return shapely.Polygon([(lon + radius_km * math.cos(t) / km_lon(lat), lat + radius_km * math.sin(t) / KM_LAT) for t in a])


def fmt_point(lat: float, lon: float) -> str:
    return f"{abs(lat):.2f}° {'N' if lat >= 0 else 'S'}, {abs(lon):.2f}° {'E' if lon >= 0 else 'W'}"


def find_region(country: str, region: str, cache=None) -> dict:
    """The first- or second-level unit of a country with that name: dict(name, geom, level, iso, country)."""
    from .. import placenames as P

    hit = B.country_code(country)
    if not hit:
        raise ValueError(f"no country named {country!r} (give a name such as \"Brazil\" or a code such as BRA)")
    iso, cname = hit
    want = plain(region)
    near = []
    for level in ("admin1", "admin2"):
        us = P.units(iso, level, cache)
        for u in us:
            if plain(u["name"]) == want:
                return dict(name=u["name"], geom=u["geom"], level=level, iso=iso, country=cname)
        near += [u["name"] for u in us if want in plain(u["name"]) or plain(u["name"]) in want]
    for level in ("admin1", "admin2"):
        for u in P.units(iso, level, cache):
            if want in plain(u["name"]):
                return dict(name=u["name"], geom=u["geom"], level=level, iso=iso, country=cname)
    raise ValueError(f"no state, province or district named {region!r} in {cname}" + (f"; did you mean {', '.join(near[:5])}?" if near else ""))


def regions_of(country: str, level: str = "admin1", cache=None) -> list[str]:
    """The names of the first-level (or second-level) units of a country, in alphabetical order."""
    from .. import placenames as P

    hit = B.country_code(country)
    if not hit:
        raise ValueError(f"no country named {country!r}")
    return sorted(u["name"] for u in P.units(hit[0], level, cache) if u["name"])


def locate(country=None, region=None, lat=None, lon=None, radius_km=None, box=None, aspect: float = MAP_ASPECT, cache=None,
           max_radius_km: float = 400.0) -> dict:
    """Where the map is: a point and a radius (wins when given), else a region of a country, else a country, else a box.

    Parameters
    ----------
    country, region : names (or ISO3 code for the country); region = a state/province/division or a district
    lat, lon, radius_km : a point and the radius of the circle round it (km, 1 to ``max_radius_km``)
    box : (west, south, east, north) in degrees
    aspect : width / height of the map rectangle on the ground (the box is widened to it)
    """
    import shapely

    if lat is not None and lon is not None:
        lat, lon = float(lat), float(((float(lon) + 180) % 360) - 180)
        if not -85 <= lat <= 85:
            raise ValueError(f"lat must be between -85 and 85 (got {lat:g})")
        r = float(radius_km or 25)
        if not 1 <= r <= max_radius_km:
            raise ValueError(f"radius_km must be between 1 and {max_radius_km:g} (got {r:g})")
        shape = circle(lat, lon, r)
        hit = B.country_at(lat, lon)
        return dict(box=fit_box(shape.bounds, aspect, 0.04), shape=shape, kind="circle", label=f"{r:g} km round {fmt_point(lat, lon)}",
                    isos=[hit[0]] if hit else [], country=hit[1] if hit else "", centre=(lat, lon), radius_km=r)
    if country and region:
        u = find_region(country, region, cache)
        b = fit_box(u["geom"].bounds, aspect)
        c = u["geom"].representative_point()
        return dict(box=b, shape=u["geom"], kind="region", label=f"{u['name']}, {u['country']}", isos=[u["iso"]], country=u["country"],
                    centre=(c.y, c.x), level=u["level"], region=u["name"])
    if country:
        hit = B.country_code(country)
        if not hit:
            raise ValueError(f"no country named {country!r}")
        g = next(g for a3, _n, g in B._countries("50m") if a3 == hit[0])
        main = max(getattr(g, "geoms", [g]), key=lambda q: q.area)            # (the mainland: far islands would shrink the map)
        keep = shapely.unary_union([q for q in getattr(g, "geoms", [g]) if q.distance(main) < 3.0])
        c = main.representative_point()
        return dict(box=fit_box(keep.bounds, aspect), shape=keep, kind="country", label=hit[1], isos=[hit[0]], country=hit[1], centre=(c.y, c.x))
    if box is not None:
        w, s, e, n = (float(v) for v in box)
        if not (w < e and s < n):
            raise ValueError(f"box must be (west, south, east, north) with west < east and south < north (got {box})")
        b = fit_box((w, s, e, n), aspect, 0.0)
        hit = B.country_at((s + n) / 2, (w + e) / 2)
        return dict(box=b, shape=None, kind="box", label=f"{fmt_point((s + n) / 2, (w + e) / 2)}", isos=[hit[0]] if hit else [],
                    country=hit[1] if hit else "", centre=((s + n) / 2, (w + e) / 2))
    raise ValueError("say where: lat= and lon= (with radius_km=), or country= (with region=), or box=(west, south, east, north)")


# ------------------------------------------------------------------------------------------------------------ the grid
_STEPS_M = (10, 20, 30, 40, 50, 60, 80, 100, 120, 150, 200, 250, 300, 400, 500, 750, 1000, 1500, 2000, 3000, 5000)


def grid(box, max_cells: float = 1.6e6, cell_m: float | None = None, min_cell_m: float = 10.0) -> dict:
    """The grid of a map box ``(west, south, east, north)``: cells that are square on the ground.

    ``cell_m`` (metres) is chosen so that the grid has at most ``max_cells`` cells, never finer than ``min_cell_m``.
    Returns dict(box, lon, lat (cell centres, north first), shape (rows, cols), cell_m, dx, dy (degrees),
    transform (affine, for rasterio), km2 (area of one cell at the middle latitude))."""
    from rasterio.transform import from_origin

    w, s, e, n = (float(v) for v in box)
    lat0 = 0.5 * (s + n)
    wk, hk = (e - w) * km_lon(lat0), (n - s) * KM_LAT
    if cell_m is None:
        cell_m = max(float(min_cell_m), math.sqrt(wk * hk * 1e6 / max_cells))
        cell_m = float(next((c for c in _STEPS_M if c >= cell_m), math.ceil(cell_m / 1000) * 1000))
    dx, dy = cell_m / 1000 / km_lon(lat0), cell_m / 1000 / KM_LAT
    nx, ny = max(8, int(round((e - w) / dx))), max(8, int(round((n - s) / dy)))
    return dict(box=(w, n - ny * dy, w + nx * dx, n), lon=w + (np.arange(nx) + 0.5) * dx, lat=n - (np.arange(ny) + 0.5) * dy,
                shape=(ny, nx), cell_m=float(cell_m), dx=dx, dy=dy, transform=from_origin(w, n, dx, dy), km2=(cell_m / 1000) ** 2)


def cell_km2(g: dict) -> np.ndarray:
    """Area of the cells of each grid row in km² (cells are a fixed step in degrees; rows nearer the pole are narrower)."""
    return (g["dy"] * KM_LAT) * (g["dx"] * 111.320 * np.cos(np.radians(g["lat"])))


def outline_mask(g: dict, shape) -> np.ndarray:
    """True for the grid cells inside a shapely outline (None = everywhere)."""
    if shape is None:
        return np.ones(g["shape"], bool)
    from rasterio.features import rasterize

    return rasterize([(shape, 1)], out_shape=g["shape"], transform=g["transform"], fill=0, dtype="uint8").astype(bool)


def districts(g: dict, isos, level: str = "auto", cache=None) -> dict:
    """The districts of the map rasterised on the grid: municipalities (admin3) on a small map where geoBoundaries has
    them, else districts (admin2), else first-level regions (admin1). ``level`` = "auto" or one of these.

    Returns dict(labels (int array, 0 = none), names [..], level, isos): cell value k belongs to names[k-1]."""
    from rasterio.features import rasterize

    from .. import placenames as P

    w, s, e, n = g["box"]
    if level == "auto":
        order = ("admin3", "admin2", "admin1") if (e - w) < 0.9 else ("admin2", "admin1")
    else:
        order = (level,) + tuple(x for x in ("admin2", "admin1") if x != level)
    for lev in order:
        shapes, names = [], []
        for iso in isos:
            try:
                us = P.units(iso, lev, cache)
            except Exception:  # noqa: BLE001
                us = []
            for u in us:
                b = u["geom"].bounds
                if b[2] < w or b[0] > e or b[3] < s or b[1] > n or not u["name"]:
                    continue
                names.append(u["name"])
                shapes.append((u["geom"], len(names)))
        if len(shapes) >= (2 if lev == "admin3" else 1):
            lab = rasterize(shapes, out_shape=g["shape"], transform=g["transform"], fill=0, dtype="int32")
            return dict(labels=lab, names=names, level=lev, isos=list(isos))
    return dict(labels=np.zeros(g["shape"], "int32"), names=[], level=order[-1], isos=list(isos))


def by_district(mask, g: dict, D: dict, inside=None, seen=None) -> list[dict]:
    """Area of the True cells of ``mask`` per district, largest first: dict(name, km2, share (of the part of the
    district seen inside the map), district_km2)."""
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
    rows = [dict(name=D["names"][k - 1], km2=float(fl[k]), district_km2=float(tot[k]), share=float(fl[k] / tot[k]) if tot[k] > 0 else 0.0)
            for k in range(1, n) if tot[k] > 0]
    rows.sort(key=lambda r: -r["km2"])
    return rows
