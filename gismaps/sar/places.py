"""gismaps.sar.places: turn "a country", "a region of a country" or "a point and a radius" into the box of a map.

``locate(...)`` returns the place as a dictionary:

    box      (west, south, east, north) of the map, already in the shape of the picture
    shape    the outline inside which areas are counted (a shapely geometry in lon/lat), or None = the whole box
    kind     "circle", "region", "country" or "box"
    label    a short name for titles ("Sylhet, Bangladesh"; "90 km round 24.90° N, 91.40° E")
    isos     ISO codes of the countries in the box (for district lines and names)
    centre   (lat, lon)

Names come from Natural Earth (countries) and geoBoundaries (regions and districts) through ``gismaps.boundaries`` and
``gismaps.placenames``; nothing is typed by hand.
"""
from __future__ import annotations

import math
import unicodedata

from .. import boundaries as B

KM_LAT = 110.574                                        # km in one degree of latitude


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
        for u in us:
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


def locate(country=None, region=None, lat=None, lon=None, radius_km=None, box=None, aspect: float = 1216 / 748, cache=None) -> dict:
    """Where the map is: a point and a radius (wins when given), else a region of a country, else a country, else a box."""
    import shapely

    if lat is not None and lon is not None:
        lat, lon = float(lat), float(((float(lon) + 180) % 360) - 180)
        r = float(radius_km or 50)
        if not 2 <= r <= 400:
            raise ValueError(f"radius_km must be between 2 and 400 (got {r:g})")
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
        b = fit_box((w, s, e, n), aspect, 0.0)
        hit = B.country_at((s + n) / 2, (w + e) / 2)
        return dict(box=b, shape=None, kind="box", label=f"{fmt_point((s + n) / 2, (w + e) / 2)}", isos=[hit[0]] if hit else [],
                    country=hit[1] if hit else "", centre=((s + n) / 2, (w + e) / 2))
    raise ValueError("say where: lat= and lon= (with radius_km=), or country= (with region=), or box=(west, south, east, north)")
