"""gismaps.boundaries: open boundary lines for any map in this repository (the code downloads them; nothing to upload).

Levels (highest first):
  "country"  coastline + country borders             Natural Earth (public domain)
  "admin1"   states, provinces, divisions            Natural Earth 1:10m admin-1 (public domain), else geoBoundaries ADM1
  "admin2"   districts, counties                     geoBoundaries gbOpen ADM2 (licence per layer, on the frame)
  "admin3"   sub-districts (upazila, tehsil, ...)    geoBoundaries gbOpen ADM3 (licence per layer, on the frame)
  "city"     the administrative outline of one city  OpenStreetMap via Overpass (ODbL, (c) OpenStreetMap contributors),
                                                     else the geoBoundaries ADM4/ADM3 unit that holds the city's point
plus "none" and "auto" (a level that suits the size of the map).

Three calls:
  levels(place)                          what exists for a country (ISO code or name) or a (lat, lon) point
  get(level, country=, bbox=, city=)     the lines of one level, with the level really used and the credit
  draw_on(lat, lon, lines, width=)       the lines as a 0..1 picture on a lat/lon grid

When a level does not exist for a place, ``get`` falls back city -> admin3 -> admin2 -> admin1 -> country and says so
(``used``, ``note``). Everything fetched is cached in ``cache`` (default ``gismaps_work/boundaries``).
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np

LEVELS = ("none", "country", "admin1", "admin2", "admin3", "city")
CHAIN = ("city", "admin3", "admin2", "admin1", "country")            # the fallback order
WIDTHS = {"coast": 1.1, "country": 2.0, "admin1": 1.3, "admin2": 0.8, "admin3": 0.6, "city": 1.5}   # thicker = higher level
PLAIN = {"country": "country", "admin1": "first-level divisions", "admin2": "districts", "admin3": "sub-districts", "city": "city outline"}
GEOBOUNDARIES = "https://www.geoboundaries.org/api/current/gbOpen/{iso}/{level}/"
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter")
NE_CREDIT = "Natural Earth"
GB_CREDIT = "geoBoundaries"                                  # (each layer has its own licence: see ``gb_credit``)
OSM_CREDIT = "© OpenStreetMap contributors (ODbL)"
UA = {"User-Agent": "gismaps-tutorials/0.1"}
ALIASES = {"countries": "country", "borders": "country", "state": "admin1", "states": "admin1", "division": "admin1", "divisions": "admin1",
           "province": "admin1", "provinces": "admin1", "sub-districts": "admin3", "town": "city", "district": "admin2", "districts": "admin2", "counties": "admin2", "county": "admin2", "sub-district": "admin3",
           "subdistrict": "admin3", "upazila": "admin3", "cities": "city", "off": "none", "no": "none", "": "country"}


def level_key(text) -> str:
    """One level name in its canonical spelling ("countries" -> "country", "districts" -> "admin2", ...)."""
    t = str(text if text is not None else "country").strip().lower()
    t = ALIASES.get(t, t)
    if t not in LEVELS + ("auto",):
        raise ValueError(f"boundaries must be one of {', '.join(LEVELS)}, auto (got {text!r})")
    return t


def level_list(text, bbox=None) -> list[str]:
    """The levels to draw for a ``boundaries=`` value. One name means country borders and that level ("admin2" ->
    country + districts); several names joined by "+" or given as a list are taken as they are
    ("country+admin1+city"); "auto" picks by the size of the map."""
    if isinstance(text, (list, tuple)):
        parts = [level_key(t) for t in text]
    else:
        parts = [level_key(t) for t in str(text if text is not None else "country").split("+")]
    if "none" in parts:
        return []
    if "auto" in parts:
        span = 30.0 if bbox is None else max(bbox[1] - bbox[0], bbox[3] - bbox[2])
        parts = [("country" if span > 25 else "admin1" if span > 6 else "admin2" if span > 1.5 else "admin3")]
    if len(parts) == 1:
        one = parts[0]
        parts = ["country"] if one == "country" else ["country", one]
    return [k for k in LEVELS if k in parts]


def short_licence(text: str) -> str:
    """A licence name short enough for a source line ("Creative Commons Attribution 3.0 Intergovernmental
    Organisations (CC BY 3.0 IGO)" -> "CC BY 3.0 IGO")."""
    t = " ".join(str(text or "").split())
    if "(" in t and t[t.index("(") + 1:].startswith("CC"):
        return t[t.index("(") + 1:t.index(")")]
    for long, short in (("Open Data Commons Open Database License", "ODbL"), ("Open Data Commons Public Domain Dedication and License (PDDL)", "PDDL"),
                        ("Open Data Commons Attribution License", "ODC-By"), ("Creative Commons Attribution-ShareAlike", "CC BY-SA"),
                        ("Creative Commons Attribution", "CC BY")):
        if t.startswith(long):
            return (short + t[len(long):]).replace(" License", "").replace(" International", "").strip()
    return t or "licence not stated"


def licence(iso: str, adm: str, cache=None) -> str:
    """The licence of one geoBoundaries layer ("BGD", "ADM2") from the shipped table, else from its metadata."""
    row = _table().get(iso, {}).get(adm[-1])
    if row and len(row) > 2:
        return row[2]
    try:
        return short_licence(metadata(iso, cache)[adm]["licence"])
    except Exception:  # noqa: BLE001
        return "licence not stated"


def gb_credit(layers, cache=None) -> str:
    """The source text of the geoBoundaries layers drawn: "geoBoundaries (BGD ADM2, CC BY 3.0 IGO; IND ADM2, ...)"."""
    return "geoBoundaries (" + "; ".join(f"{iso} {adm}, {licence(iso, adm, cache)}" for iso, adm in layers) + ")"


def _cache(cache) -> Path:
    c = Path(cache) if cache else Path.cwd() / "gismaps_work" / "boundaries"
    c.mkdir(parents=True, exist_ok=True)
    return c


def _fetch(url: str, timeout: float = 120, data: bytes | None = None) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA, data=data), timeout=timeout) as r:
        return r.read()


def _shapes(resolution: str, category: str, name: str):
    import cartopy.io.shapereader as shp
    return shp.Reader(shp.natural_earth(resolution=resolution, category=category, name=name))


def _geom_lines(geom) -> list[np.ndarray]:
    t = geom.geom_type
    if t in ("LineString", "LinearRing"):
        return [np.asarray(geom.coords)[:, :2]]
    if t == "Polygon":
        return [np.asarray(r.coords)[:, :2] for r in (geom.exterior, *geom.interiors)]
    return [ln for g in getattr(geom, "geoms", []) for ln in _geom_lines(g)]


def clip(coords: np.ndarray, bbox) -> list[np.ndarray]:
    """The runs of a lon/lat polyline inside ``bbox`` = (south, north, west, east); longitude + 360 where that fits."""
    if bbox is None:
        return [coords]
    s, n, w, e = bbox
    out = []
    for shift in ((0, 360) if e > 180 else (0,)):
        x, y = coords[:, 0] + shift, coords[:, 1]
        ok = (x >= w - 0.3) & (x <= e + 0.3) & (y >= s - 0.3) & (y <= n + 0.3)
        if not ok.any():
            continue
        cut = np.where(np.diff(ok.astype(int)) != 0)[0] + 1
        for seg_ok, seg in zip(np.split(ok, cut), np.split(np.c_[x, y], cut)):
            if seg_ok[0] and len(seg) >= 2:
                out.append(seg)
    return out


def simplify(lines: list[np.ndarray], tolerance: float) -> list[np.ndarray]:
    """Drop the points that move a line by less than ``tolerance`` degrees (about half a pixel of the map)."""
    if not tolerance or tolerance <= 0:
        return lines
    import shapely
    out = []
    for ln in lines:
        if len(ln) > 8:
            ln = np.asarray(shapely.simplify(shapely.LineString(ln), tolerance).coords)
        if len(ln) >= 2:
            out.append(ln)
    return out


@lru_cache(maxsize=4)
def _countries(resolution: str = "50m"):
    return [(r.attributes["ADM0_A3"], r.attributes["NAME_LONG"], r.geometry)
            for r in _shapes(resolution, "cultural", "admin_0_countries").records()]


def country_at(lat: float, lon: float) -> tuple[str, str] | None:
    """(ISO code, name) of the country that holds the point, or of the nearest one within about 1 degree; else None."""
    import shapely
    lon = ((lon + 180) % 360) - 180
    p = shapely.Point(lon, lat)
    best = None
    for a3, name, g in _countries():
        x0, y0, x1, y1 = g.bounds
        if x0 - 1 <= lon <= x1 + 1 and y0 - 1 <= lat <= y1 + 1:
            d = g.distance(p)
            if d == 0:
                return a3, name
            if d < 1.0 and (best is None or d < best[0]):
                best = (d, a3, name)
    return (best[1], best[2]) if best else None


def country_code(place) -> tuple[str, str] | None:
    """(ISO code, name) for an ISO code, a country name or a (lat, lon) point."""
    if isinstance(place, (tuple, list)) and len(place) == 2 and not isinstance(place[0], str):
        return country_at(float(place[0]), float(place[1]))
    t = str(place).strip()
    for a3, name, _g in _countries():
        if t.upper() == a3 or t.lower() == name.lower():
            return a3, name
    for a3, name, _g in _countries():
        if t.lower() in name.lower():
            return a3, name
    return None


# ---------------------------------------------------------------------------------------------- what exists for a place
@lru_cache(maxsize=1)
def _table() -> dict:
    """The shipped table of geoBoundaries levels per country (``data/boundaries/boundary_levels.json``), or {}."""
    try:
        from . import data as _data
        return json.loads(Path(_data.path("boundaries", "boundary_levels.json")).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001  (no table: ``levels`` asks geoBoundaries itself)
        return {}


def metadata(iso: str, cache=None) -> dict:
    """geoBoundaries metadata of one country: {"ADM1": {"name": "Division", "count": 8, "licence": ..., "url": ...}, ...}."""
    f = _cache(cache) / f"geoboundaries_{iso}_meta.json"
    if not f.exists():
        doc = json.loads(_fetch(GEOBOUNDARIES.format(iso=iso, level="ALL"), 60).decode("utf-8"))
        doc = doc if isinstance(doc, list) else [doc]
        f.write_text(json.dumps({m["boundaryType"]: dict(name=str(m.get("boundaryCanonical") or "").strip(), count=int(m.get("admUnitCount") or 0),
                                                         licence=m.get("boundaryLicense", ""), url=m.get("simplifiedGeometryGeoJSON") or m.get("gjDownloadURL"))
                                 for m in doc if "boundaryType" in m}), encoding="utf-8")
    return json.loads(f.read_text(encoding="utf-8"))


def levels(place, city: str | None = None, cache=None, online: bool = True) -> dict:
    """What can be drawn for a country (ISO code or name) or a (lat, lon) point.

    Returns ``{"iso", "name", "levels": [{"level", "name", "count", "source"}, ...], "text"}``; ``text`` is one line
    such as "Bangladesh: country, division (8), district (64), subdistricts (544), city: Dhaka". ``city`` (a name) adds
    the city level; it is looked for only when it is asked for with ``get("city", ...)``."""
    who = country_code(place)
    if who is None:
        return dict(iso=None, name=None, levels=[dict(level="country", name="country", count=None, source=NE_CREDIT)], text="open sea: country borders only")
    iso, name = who
    rows = [dict(level="country", name="country", count=1, source=NE_CREDIT)]
    meta = _table().get(iso)
    if meta is None and online:
        try:
            m = metadata(iso, cache)
            meta = {k[-1]: [v["name"], v["count"], short_licence(v["licence"])] for k, v in m.items() if k[:3] == "ADM" and k != "ADM0"}
        except Exception:  # noqa: BLE001  (no network: Natural Earth levels only)
            meta = None
    meta = meta or {}
    for k, lev in (("1", "admin1"), ("2", "admin2"), ("3", "admin3")):
        if k in meta:
            rows.append(dict(level=lev, name=(meta[k][0] if meta[k][0] and meta[k][0].lower() != "unknown" else PLAIN[lev]).lower(), count=meta[k][1], source=NE_CREDIT if k == "1" else f"geoBoundaries ({iso} ADM{k}, {meta[k][2] if len(meta[k]) > 2 else licence(iso, 'ADM' + k, cache)})"))
        elif k == "1":
            rows.append(dict(level=lev, name=PLAIN[lev], count=None, source=NE_CREDIT))
    if city:
        rows.append(dict(level="city", name=f"city: {city}", count=1, source=OSM_CREDIT))
    text = name + ": " + ", ".join(r["name"] + (f" ({r['count']})" if r["count"] and r["level"] not in ("country", "city") else "") for r in rows)
    return dict(iso=iso, name=name, levels=rows, text=text)


# ------------------------------------------------------------------------------------------------------- the line sources
def geoboundaries(iso: str, level: str, cache=None) -> list[np.ndarray]:
    """Boundary lines of one country and level ("ADM1" ... "ADM4") from geoBoundaries gbOpen (simplified GeoJSON)."""
    import shapely.geometry as sg
    f = _cache(cache) / f"geoboundaries_{iso}_{level}.geojson"
    if not f.exists():
        meta = json.loads(_fetch(GEOBOUNDARIES.format(iso=iso, level=level), 60).decode("utf-8"))
        f.write_bytes(_fetch(meta.get("simplifiedGeometryGeoJSON") or meta["gjDownloadURL"], 240))
    doc = json.loads(f.read_text(encoding="utf-8"))
    return [ln for ft in doc["features"] if ft.get("geometry") for ln in _geom_lines(sg.shape(ft["geometry"]))]


def _unit_at(iso: str, level: str, lat: float, lon: float, cache=None, named: str | None = None):
    """The geoBoundaries units of ``level`` named like ``named`` within about 50 km of the point (or, with no name, the
    unit that holds the point): (name, lines) or None."""
    import shapely
    import shapely.geometry as sg
    geoboundaries(iso, level, cache)
    doc = json.loads((_cache(cache) / f"geoboundaries_{iso}_{level}.geojson").read_text(encoding="utf-8"))
    p = shapely.Point(lon, lat)
    hits = []
    for ft in doc["features"]:
        if not ft.get("geometry"):
            continue
        nm = str(ft.get("properties", {}).get("shapeName", ""))
        if named and named.lower() not in nm.lower():
            continue
        g = sg.shape(ft["geometry"])
        if (g.distance(p) < 0.45) if named else g.contains(p):
            hits.append((nm, g))
    if not hits:
        return None
    if len(hits) > 1 and named:                              # (several pieces named like the city: their common outline)
        g = shapely.union_all([h[1].buffer(0) for h in hits])
        return f"{named} ({len(hits)} units)", _geom_lines(g)
    return hits[0][0], _geom_lines(hits[0][1])


def _nominatim(city: str, lat=None, lon=None) -> list[dict]:
    """City outlines from the OpenStreetMap search service (Nominatim): administrative relations named like the city."""
    import shapely.geometry as sg
    q = urllib.parse.urlencode({"q": city, "format": "jsonv2", "polygon_geojson": 1, "polygon_threshold": 0.001, "limit": 8,
                                "featureType": "city", "accept-language": "en"})
    out = []
    for el in json.loads(_fetch("https://nominatim.openstreetmap.org/search?" + q, 60).decode("utf-8")):
        if el.get("osm_type") != "relation" or el.get("geojson", {}).get("type") not in ("Polygon", "MultiPolygon"):
            continue
        b = [float(v) for v in el["boundingbox"]]            # south, north, west, east
        mid = [(b[0] + b[1]) / 2, (b[2] + b[3]) / 2]
        if lat is not None and abs(mid[0] - lat) + abs(mid[1] - lon) > 1.0:
            continue
        out.append(dict(name=str(el.get("name") or city), admin_level="", span=max(b[1] - b[0], b[3] - b[2]), mid=mid,
                        lines=[ln.tolist() for ln in _geom_lines(sg.shape(el["geojson"]))]))
    return out


def osm_city(city: str, lat: float | None = None, lon: float | None = None, cache=None) -> dict | None:
    """The administrative outline of a city from OpenStreetMap (Overpass): the boundary=administrative relation whose
    name is the city's, nearest the point when one is given. ``{"name", "admin_level", "lines"}`` or None."""
    key = urllib.parse.quote(f"{city}_{'' if lat is None else round(lat, 1)}_{'' if lon is None else round(lon, 1)}".lower(), safe="")
    f = _cache(cache) / f"osm_city_{key}.json"
    if not f.exists():
        try:                                                 # (1) the OpenStreetMap search service: quick, one request
            rels = _nominatim(city, lat, lon)
            if rels:
                f.write_text(json.dumps(rels), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    if not f.exists():                                       # (2) Overpass
        safe = "".join(ch for ch in city if ch.isalnum() or ch in " -'.").strip()
        area = "" if lat is None else f"({lat - 0.6:.3f},{lon - 0.6:.3f},{lat + 0.6:.3f},{lon + 0.6:.3f})"
        pat = f"^{safe}( City| City Corporation| Municipality| Metropolitan City)?$"
        q = (f'[out:json][timeout:60];(relation["boundary"="administrative"]["name:en"~"{pat}",i]{area};'
             f'relation["boundary"="administrative"]["name"~"{pat}",i]{area};);out geom;')
        doc, err = None, None
        for url in OVERPASS:
            try:
                doc = json.loads(_fetch(url, 90, data=urllib.parse.urlencode({"data": q}).encode()).decode("utf-8"))
                break
            except Exception as e:  # noqa: BLE001
                err = e
        if doc is None:
            raise OSError(f"Overpass did not answer ({type(err).__name__}: {err})")
        rels = []
        for el in doc.get("elements", []):
            ways = [[(g["lon"], g["lat"]) for g in m["geometry"]] for m in el.get("members", []) if m.get("type") == "way" and m.get("role") != "inner" and m.get("geometry")]
            if ways:
                b = el.get("bounds", {})
                rels.append(dict(name=el["tags"].get("name:en") or el["tags"].get("name", city), admin_level=el["tags"].get("admin_level", ""),
                                 span=max(b.get("maxlat", 0) - b.get("minlat", 0), b.get("maxlon", 0) - b.get("minlon", 0)),
                                 mid=[(b.get("minlat", 0) + b.get("maxlat", 0)) / 2, (b.get("minlon", 0) + b.get("maxlon", 0)) / 2], lines=ways))
        if not rels:
            return None
        f.write_text(json.dumps(rels), encoding="utf-8")
    rels = [r for r in json.loads(f.read_text(encoding="utf-8")) if 0.01 < r["span"] < 1.5]      # (a city, not a province of the same name)
    if not rels:
        return None

    def rank(r):                                             # deepest administrative level first, then the nearest
        try:
            lev = -int(r["admin_level"])
        except ValueError:
            lev = 0
        d = 0.0 if lat is None else abs(r["mid"][0] - lat) + abs(r["mid"][1] - lon)
        return (round(d, 1) > 0.4, lev, d)
    r = sorted(rels, key=rank)[0]
    return dict(name=r["name"], admin_level=r["admin_level"], lines=[np.asarray(w, float) for w in r["lines"]])


def _natural_earth(level: str, bbox, main, detail: str) -> list[np.ndarray]:
    out = []
    if level == "coast":
        geoms = _shapes(detail, "physical", "coastline").geometries()
    elif level == "country":
        geoms = _shapes(detail, "cultural", "admin_0_boundary_lines_land").geometries()
    else:
        geoms = (r.geometry for r in _shapes("10m", "cultural", "admin_1_states_provinces_lines").records()
                 if not main or (r.attributes.get("ADM0_A3") or r.attributes.get("adm0_a3")) in main)
    for g in geoms:
        for ln in _geom_lines(g):
            out += clip(ln, bbox)
    return out


# ------------------------------------------------------------------------------------------------------------- one level
def get(level: str, country=None, bbox=None, city=None, cache=None, tolerance: float = 0.0, detail: str = "50m", point=None, log=print) -> dict:
    """The boundary lines of one level.

    level      "country", "admin1", "admin2", "admin3" or "city" ("coast" gives the coastline alone)
    country    ISO code(s) or name(s) of the countries whose divisions are wanted; not needed for "country"
    bbox       (south, north, west, east): the lines are cut to it
    city       the city's name for level "city" (``point`` = its (lat, lon) helps to find the right one)
    tolerance  degrees; points that move a line by less are dropped (give about half a pixel of the map)

    Returns ``{"level": asked, "used": level really drawn, "lines": [(n, 2) lon/lat arrays], "credit": source text,
    "name": what the level is called there, "note": "" or why a lower level was not there}``. Falls back
    city -> admin3 -> admin2 -> admin1 -> country; ``log`` gets one line when that happens."""
    asked = "coast" if level == "coast" else level_key(level)
    isos = [country_code(c) for c in ([country] if isinstance(country, str) else list(country or []))]
    isos = [c[0] for c in isos if c]
    if not isos and point is not None and country_at(*point):
        isos = [country_at(*point)[0]]
    res = dict(level=asked, used=asked, lines=[], credit=NE_CREDIT, name=PLAIN.get(asked, asked), note="")
    if asked in ("coast", "country"):
        res["lines"] = simplify(_natural_earth(asked, bbox, None, detail), tolerance)
        return res
    why = []
    for lev in CHAIN[CHAIN.index(asked):]:
        try:
            lines, credit, name = [], NE_CREDIT, PLAIN[lev]
            if lev == "city":
                if not city:
                    raise LookupError("no city was named")
                hit = None
                try:
                    hit = osm_city(city, *(point or (None, None)), cache=cache)
                except OSError as err:
                    why.append(str(err))
                if hit:
                    lines, credit, name = hit["lines"], OSM_CREDIT, f"{hit['name']} (OpenStreetMap)"
                elif point is not None and isos:
                    for adm in ("ADM3", "ADM4"):             # (a unit that carries the city's name, never an unnamed ward)
                        try:
                            unit = _unit_at(isos[0], adm, point[0], point[1], cache, named=city)
                        except Exception:  # noqa: BLE001
                            unit = None
                        if unit:
                            lines, credit, name = unit[1], gb_credit([(isos[0], adm)], cache), f"{unit[0]} (geoBoundaries {adm})"
                            break
                if not lines:
                    raise LookupError(f"no city outline for {city} in OpenStreetMap or geoBoundaries")
            elif lev in ("admin3", "admin2"):
                if not isos:
                    raise LookupError("no country to take the divisions from")
                miss, got = [], []
                for iso in isos:                             # (every named country that has the level)
                    try:
                        lines += geoboundaries(iso, "ADM" + lev[-1], cache)
                        got.append((iso, "ADM" + lev[-1]))
                    except Exception as err:  # noqa: BLE001
                        miss.append(f"{iso}: {type(err).__name__}")
                if not lines:
                    raise LookupError(f"geoBoundaries has no {PLAIN[lev]} for {', '.join(miss)}")
                credit = gb_credit(got, cache)
            elif lev == "admin1":
                lines = _natural_earth("admin1", None, isos, detail) if isos else []
                if not lines and isos:
                    lines, credit = geoboundaries(isos[0], "ADM1", cache), gb_credit([(isos[0], "ADM1")], cache)
                if not lines:
                    raise LookupError("no first-level division lines here")
            else:
                lines = _natural_earth("country", None, None, detail)
            cut = [seg for ln in lines for seg in clip(np.asarray(ln, float), bbox)]
            if not cut and lev != "country":
                raise LookupError(f"no {PLAIN[lev]} inside the map")
            res.update(used=lev, lines=simplify(cut, tolerance), credit=credit, name=name)
            break
        except Exception as err:  # noqa: BLE001  (this level is not there: try the next higher one)
            why.append(f"{PLAIN[lev]}: {type(err).__name__ if not isinstance(err, LookupError) else ''} {err}".replace(":  ", ": "))
    if res["used"] != asked:
        res["note"] = f"boundaries: {PLAIN[asked]} not available ({'; '.join(why)[:160]}); drew {PLAIN[res['used']]} instead"
        log(res["note"])
    return res


def get_many(boundaries, country=None, bbox=None, city=None, cache=None, tolerance: float = 0.0, detail: str = "50m", point=None, log=print) -> dict:
    """Every level of a ``boundaries=`` value at once ("admin2", "country+admin1+city", "auto", a list ...).

    Returns ``{"lines": {"coast": [...], "country": [...], ...}, "used": [levels drawn], "credits": [sources really
    used], "notes": [fallback messages], "key": short legend text}``."""
    want = level_list(boundaries, bbox)
    out = dict(lines={}, used=[], credits=[], notes=[], key="", names={}, credit_of={})
    if not want:
        return out
    for lev in ["coast"] + want:
        r = get(lev, country, bbox, city, cache, tolerance, detail, point, log)
        if r["lines"] and r["used"] not in out["lines"]:
            out["lines"][r["used"]] = r["lines"]
            out["names"][r["used"]] = r["name"]
            out["credit_of"][r["used"]] = r["credit"]
            if r["credit"] not in out["credits"]:
                out["credits"].append(r["credit"])
            if r["used"] != "coast":
                out["used"].append(r["used"])
        if r["note"]:
            out["notes"].append(r["note"])
    out["key"] = ", ".join(["coast"] + [PLAIN[k] if k != "country" else "borders" for k in out["used"]])
    return out


# -------------------------------------------------------------------------------------------------------------- drawing
def draw_on(lat: np.ndarray, lon: np.ndarray, lines: list[np.ndarray], width: float = 1.5) -> np.ndarray:
    """Draw lon/lat polylines on a regular lat/lon grid -> a 0..1 array of shape (len(lat), len(lon)), rows in the
    order of ``lat``. ``lat`` and ``lon`` are the 1-D cell centres (evenly spaced); ``width`` is in grid cells."""
    from PIL import Image, ImageDraw
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    s, n, w, e = lat.min(), lat.max(), lon.min(), lon.max()
    H, W = len(lat), len(lon)
    ry, rx = (n - s) / max(H - 1, 1), (e - w) / max(W - 1, 1)
    k = 3                                                    # draw 3x and average: smooth lines
    im = Image.new("L", (W * k, H * k), 0)
    d = ImageDraw.Draw(im)
    for ln in lines:
        ln = np.asarray(ln, float)
        xy = np.c_[(ln[:, 0] - w) / rx * k, (n - ln[:, 1]) / ry * k]
        d.line([tuple(p) for p in xy], fill=255, width=max(1, int(round(width * k))), joint="curve")
    a = np.asarray(im.resize((W, H), Image.LANCZOS), np.float32) / 255.0
    return a[::-1] if lat[0] < lat[-1] else a


def build_table(path, log=print) -> Path:
    """Write the table of levels per country ({"BGD": {"1": ["Division", 8, "CC0 1.0"], "2": [...], ...}, ...:
    local name, number of units, licence of the layer) from the
    geoBoundaries metadata of every country (one request)."""
    doc = json.loads(_fetch(GEOBOUNDARIES.format(iso="ALL", level="ALL"), 180).decode("utf-8"))
    tab: dict = {}
    for m in doc:
        t = m.get("boundaryType", "")
        if t[:3] == "ADM" and t != "ADM0" and t[-1] in "1234":
            tab.setdefault(m["boundaryISO"], {})[t[-1]] = [str(m.get("boundaryCanonical") or "").strip(), int(m.get("admUnitCount") or 0),
                                                           short_licence(m.get("boundaryLicense", ""))]
    path = Path(path)
    path.write_text(json.dumps(tab, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    log(f"{path.name}: {len(tab)} countries, {path.stat().st_size / 1e3:.0f} kB")
    return path
