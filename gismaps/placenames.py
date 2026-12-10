"""gismaps.placenames: say in words where a point is, and choose the names a map should show around it.

A weather map is easier to read when it says where things are. This module turns a position (the eye of a storm, a
river reach, any point) into names, from open sources only and with no name typed by hand:

``now_over(lat, lon)``            "Satkhira district · Khulna division · Bangladesh" on land, or
                                  "Over the Bay of Bengal · 120 km south of Khulna" at sea: the district and the
                                  first-level division that hold the point (geoBoundaries), the country (Natural
                                  Earth), the sea (Natural Earth marine areas) and the nearest listed city
``context(box)``                  the names a map of a box should always carry: countries (for faint spaced capitals),
                                  seas and bays (for italics) and a few large cities (dots with names)
``nearest_units(isos, lat, lon, n)``  the n nearest districts with their distance in km (for a short list)
``proximity_labels(eye, to_xy, size, ...)``  district names near a moving point, for labels that fade in as it comes
                                  near and out after: chosen by distance, placed without overlap, kept out of circles
                                  you name (lenses), at most ``max_labels`` at once
``district_at`` / ``units``       the pieces the three are made of

Sources: geoBoundaries gbOpen (CC BY 4.0) through ``gismaps.boundaries``; Natural Earth countries, marine areas and
populated places (public domain) through cartopy and ``gismaps.gazetteer``. What was fetched is cached.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import boundaries as B
from . import gazetteer as gz

COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
CREDIT = "Place names: geoBoundaries (CC BY 4.0), Natural Earth"


def bearing(lat0: float, lon0: float, lat: float, lon: float) -> float:
    """Compass bearing in degrees (0 = north, 90 = east) from the first point to the second."""
    la0, la, dlo = np.radians(lat0), np.radians(lat), np.radians(lon - lon0)
    y = np.sin(dlo) * np.cos(la)
    x = np.cos(la0) * np.sin(la) - np.sin(la0) * np.cos(la) * np.cos(dlo)
    return float(np.degrees(np.arctan2(y, x)) % 360.0)


def compass(deg: float) -> str:
    """ "south-east" for 135 degrees."""
    return COMPASS[int((deg + 22.5) // 45) % 8]


# ---------------------------------------------------------------- the administrative units of a country
_UNITS: dict = {}


def units(iso: str, level: str = "admin2", cache=None) -> list[dict]:
    """The units of one level of one country: dict(name, geom (shapely), lat, lon (a point inside), area) each.
    ``level`` = "admin1", "admin2" or "admin3". An empty list when geoBoundaries has no such level there."""
    import shapely.geometry as sg

    key = (iso, level)
    if key not in _UNITS:
        adm = "ADM" + level[-1]
        out = []
        try:
            B.geoboundaries(iso, adm, cache)                     # (downloads once; the file stays in the cache)
            doc = json.loads((B._cache(cache) / f"geoboundaries_{iso}_{adm}.geojson").read_text(encoding="utf-8"))
            for ft in doc["features"]:
                if not ft.get("geometry"):
                    continue
                g = sg.shape(ft["geometry"]).buffer(0)
                if g.is_empty:
                    continue
                p = g.representative_point()
                out.append(dict(name=str(ft.get("properties", {}).get("shapeName", "")).strip(), geom=g, lat=p.y, lon=p.x, area=g.area))
        except Exception:  # noqa: BLE001  (no such level, or no network: no names from this level)
            out = []
        _UNITS[key] = out
    return _UNITS[key]


def level_word(iso: str, level: str) -> str:
    """What a level is called in a country ("district", "division", "province"); a plain word when it is not known."""
    for r in B.levels(iso, online=False)["levels"]:
        if r["level"] == level:
            w = r["name"].lower() if r["name"].lower() not in ("first-level divisions", "districts", "sub-districts") else ""
            w = w.split("/")[0].strip()                         # ("state / union territory" -> "state")
            w = w[:-3] + "y" if w.endswith("ies") else w[:-1] if w.endswith("s") and not w.endswith("ss") else w
            return w or {"admin1": "", "admin2": "district", "admin3": ""}[level]
    return {"admin1": "", "admin2": "district", "admin3": ""}[level]


def unit_at(iso: str, level: str, lat: float, lon: float, cache=None) -> dict | None:
    """The unit of ``level`` that holds the point, or ``None``."""
    import shapely

    p = shapely.Point(lon, lat)
    for u in units(iso, level, cache):
        b = u["geom"].bounds
        if b[0] <= lon <= b[2] and b[1] <= lat <= b[3] and u["geom"].contains(p):
            return u
    return None


district_at = unit_at


def nearest_unit(isos, level: str, lat: float, lon: float, max_km: float = 60.0, cache=None) -> tuple[dict, str] | None:
    """The unit of ``level`` that holds the point or lies nearest to it within ``max_km`` (a landfall point is on the
    coast, a hair outside every polygon), searched in the countries ``isos`` -> (unit, ISO code) or ``None``."""
    import shapely

    p = shapely.Point(lon, lat)
    best = None
    for iso in isos:
        for u in units(iso, level, cache):
            b = u["geom"].bounds
            if b[0] - 1 <= lon <= b[2] + 1 and b[1] - 1 <= lat <= b[3] + 1:
                d = u["geom"].distance(p) * 111.0
                if d <= max_km and (best is None or d < best[0]):
                    best = (d, u, iso)
    return (best[1], best[2]) if best else None


@lru_cache(maxsize=1)
def _seas():
    import cartopy.io.shapereader as shp

    out = []
    for r in shp.Reader(shp.natural_earth(resolution="10m", category="physical", name="geography_marine_polys")).records():
        a = r.attributes
        name = a.get("name_en") or a.get("name") or ""
        if name and r.geometry is not None:
            out.append((str(name), int(a.get("scalerank") or 5), r.geometry))
    return out


def sea_at(lat: float, lon: float) -> str:
    """The sea, bay or ocean that holds the point (the smallest named water of Natural Earth there), or ""."""
    import shapely

    p = shapely.Point(((lon + 180) % 360) - 180, lat)
    hits = [(g.area, name) for name, _rank, g in _seas() if g.bounds[0] <= p.x <= g.bounds[2] and g.bounds[1] <= p.y <= g.bounds[3] and g.contains(p)]
    return min(hits)[1] if hits else ""


def _country_holding(lat: float, lon: float):
    import shapely

    p = shapely.Point(((lon + 180) % 360) - 180, lat)
    for a3, name, g in B._countries("50m"):
        b = g.bounds
        if b[0] <= p.x <= b[2] and b[1] <= p.y <= b[3] and g.contains(p):
            return a3, name
    return None


def now_over(lat: float, lon: float, cache=None) -> dict:
    """Where a point is, in words.

    Returns dict(text, lines, land, country, iso, admin1, admin2, sea, city, km, direction):
      on land   ``lines`` = ["Satkhira district", "Khulna division · Bangladesh"], ``text`` = the two joined by " · "
      at sea    ``lines`` = ["Bay of Bengal", "120 km south of Khulna, Bangladesh"]; ``text`` = "Over the Bay of
                Bengal · 120 km south of Khulna, Bangladesh"
    ``city``, ``km`` and ``direction`` are the nearest listed city, its distance and where the point lies from it."""
    lat, lon = float(lat), float(((lon + 180) % 360) - 180)
    city, km = gz.nearest_city(lat, lon)
    direction = compass(bearing(city["lat"], city["lon"], lat, lon))
    c_name = next((c["name"] for c in gz.countries() if c["iso"] == city["iso"]), "")
    res = dict(land=False, country="", iso="", admin1="", admin2="", sea="", city=city["name"], km=round(km), direction=direction)
    hit = _country_holding(lat, lon)
    if hit:
        iso, name = hit
        name = next((c["name"] for c in gz.countries() if c["iso"] == iso), name)
        res.update(land=True, country=name, iso=iso)
        u2, u1 = unit_at(iso, "admin2", lat, lon, cache), unit_at(iso, "admin1", lat, lon, cache)
        w2, w1 = level_word(iso, "admin2"), level_word(iso, "admin1")
        res["admin2"] = u2["name"] if u2 else ""
        res["admin1"] = u1["name"] if u1 else ""

        def named(n, w):
            return n if not w or w.lower() in n.lower() else f"{n} {w}"

        first = named(res["admin2"], w2) if res["admin2"] else (named(res["admin1"], w1) if res["admin1"] else name)
        rest = [named(res["admin1"], w1)] if res["admin2"] and res["admin1"] and res["admin1"] != res["admin2"] else []
        if first != name:
            rest.append(name)
        res["lines"] = [first, " · ".join(rest)] if rest else [first, f"{round(km)} km {direction} of {city['name']}" if km >= 15 else f"near {city['name']}"]
        res["text"] = " · ".join(x for x in res["lines"] if x)
        return res
    res["sea"] = sea_at(lat, lon)
    where = f"{round(km / 10) * 10 if km >= 100 else round(km)} km {direction} of {city['name']}" + (f", {c_name}" if c_name else "")
    res["lines"] = [res["sea"] or "Open sea", where]
    res["text"] = (f"Over the {res['sea']}" if res["sea"] else "Over the sea") + " · " + where
    return res


# ---------------------------------------------------------------- names a map of a box should carry
def context(box, n_cities: int = 6, min_gap_km: float | None = None) -> dict:
    """The fixed names of a map: ``box`` = (west, south, east, north).

    Returns dict(countries=[(NAME, lat, lon)], seas=[(name, lat, lon)], cities=[(name, lat, lon, population)]):
    the countries with a good part inside the box (label point inside both), the named seas likewise, and the
    ``n_cities`` largest listed cities that are not too close to one another."""
    import shapely

    w, s, e, n = box
    frame = shapely.box(w, s, e, n)
    countries = []
    for a3, name, g in B._countries("50m"):
        part = g.intersection(frame)
        if part.is_empty or part.area < 0.012 * frame.area:
            continue
        big = max(getattr(part, "geoms", [part]), key=lambda q: q.area)
        p = big.representative_point()
        nm = next((c["name"] for c in gz.countries() if c["iso"] == a3), name)
        countries.append((nm.upper(), p.y, p.x, part.area))
    countries.sort(key=lambda c: -c[3])
    seas = []
    for name, rank, g in _seas():
        part = g.intersection(frame)
        if part.is_empty or part.area < 0.03 * frame.area or rank > 4 and part.area < 0.1 * frame.area:
            continue
        p = max(getattr(part, "geoms", [part]), key=lambda q: q.area).representative_point()
        seas.append((name, p.y, p.x, part.area))
    seas.sort(key=lambda c: -c[3])
    gap = min_gap_km if min_gap_km is not None else 0.11 * max(gz.km(s, w, s, e), gz.km(s, w, n, w))
    cities = []
    for p in gz.places():                                        # (largest first)
        if w < p["lon"] < e and s < p["lat"] < n and all(gz.km(p["lat"], p["lon"], c[1], c[2]) > gap for c in cities):
            cities.append((p["name"], p["lat"], p["lon"], p["pop"]))
            if len(cities) >= n_cities:
                break
    return dict(countries=[c[:3] for c in countries[:8]], seas=[c[:3] for c in seas[:4]], cities=cities)


def proximity_labels(eye, to_xy, size, isos, near_km: float = 150.0, far_km: float = 250.0, max_labels: int = 8, avoid=(),
                     level: str = "admin2", char_px: float = 13.0, height_px: float = 30.0, cache=None) -> list[dict]:
    """District names to show around a moving point.

    eye        (lat, lon) of the point (a storm's eye)
    to_xy      function (lon, lat) -> picture coordinates (x right, y down)
    size       (width, height) of the picture: labels stay inside it
    isos       the countries whose districts may be named (ISO codes)
    near_km    a district nearer than this is shown at full strength; between ``near_km`` and ``far_km`` it fades
    avoid      circles (x, y, r) no label may touch (lenses), in picture coordinates
    Returns at most ``max_labels`` of dict(name, x, y, alpha, km), nearest first; no two label boxes overlap (a box is
    ``char_px`` wide per letter and ``height_px`` high, centred on x, y)."""
    lat0, lon0 = eye
    cand = []
    for iso in isos:
        for u in units(iso, level, cache):
            d = float(gz.km(lat0, lon0, u["lat"], u["lon"]))
            if d <= far_km and u["name"]:
                cand.append((d, -u["area"], u))
    cand.sort(key=lambda c: c[:2])
    out, boxes = [], []
    W, H = size
    for d, _a, u in cand:
        x, y = (float(v) for v in to_xy(u["lon"], u["lat"]))
        hw, hh = len(u["name"]) * char_px / 2 + 8, height_px / 2
        if not (hw < x < W - hw and hh < y < H - hh):
            continue
        if any(np.hypot(max(abs(x - cx) - hw, 0), max(abs(y - cy) - hh, 0)) < r for cx, cy, r in avoid):
            continue
        if any(abs(x - bx) < hw + bw and abs(y - by) < hh + bh for bx, by, bw, bh in boxes):
            continue
        boxes.append((x, y, hw, hh))
        out.append(dict(name=u["name"], x=x, y=y, km=round(d), alpha=float(np.clip((far_km - d) / max(far_km - near_km, 1e-6), 0, 1))))
        if len(out) >= max_labels:
            break
    return out


def nearest_units(isos, lat: float, lon: float, n: int = 5, level: str = "admin2", max_km: float = 400.0, cache=None) -> list[tuple[str, int]]:
    """The ``n`` units of ``level`` nearest to a point, in the countries ``isos``: (name, distance in km), the nearest
    first; the distance is to the unit's edge, 0 for the unit that holds the point."""
    import shapely
    import shapely.ops

    lon = ((lon + 180) % 360) - 180
    p = shapely.Point(lon, lat)
    kx = 111.2 * max(np.cos(np.radians(lat)), 0.2)
    out = []
    for iso in isos:
        for u in units(iso, level, cache):
            b = u["geom"].bounds
            if b[0] - 5 <= lon <= b[2] + 5 and b[1] - 4 <= lat <= b[3] + 4 and u["name"]:
                q = shapely.ops.nearest_points(u["geom"], p)[0] if not u["geom"].contains(p) else p
                d = float(np.hypot((q.x - lon) * kx, (q.y - lat) * 111.2))
                if d <= max_km:
                    out.append((d, u["name"]))
    out.sort()
    seen, res = set(), []
    for d, name in out:
        if name not in seen:
            seen.add(name)
            res.append((name, int(round(d))))
        if len(res) >= n:
            break
    return res


def countries_near(lat: float, lon: float, km: float = 700.0, limit: int = 4) -> list[str]:
    """ISO codes of the countries with land within ``km`` of a point, the nearest first."""
    import shapely

    p = shapely.Point(((lon + 180) % 360) - 180, lat)
    deg = km / 111.0
    hits = []
    for a3, _name, g in B._countries("50m"):
        b = g.bounds
        if b[0] - deg <= p.x <= b[2] + deg and b[1] - deg <= p.y <= b[3] + deg:
            d = g.distance(p)
            if d <= deg:
                hits.append((d, a3))
    return [a for _d, a in sorted(hits)[:limit]]
