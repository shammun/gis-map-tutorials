"""gismaps.sar.catalogue: flood events of a country, an area or the world, listed from open databases.

    from gismaps.sar import events
    rows = events(country="Bangladesh", years=(2022, 2024))
    rows = events(bbox=(66, 23, 72, 29), years=2022, sources=("gdacs", "dfo", "cems"))
    print(catalogue.table(rows))

Three databases are read, none needs a key:

``gdacs``  Global Disaster Alert and Coordination System (European Commission JRC and UN OCHA): flood alerts from
           about 1990 to this week, with a point, dates and an alert level (green, orange, red). Many small green
           alerts; the orange and red ones are the well-described events.
``dfo``    DFO Flood Observatory, University of Colorado, "Global Flood Records" v0.9.0 (1985 to 2023): large floods
           with an outline, the main cause, the dead and the displaced as reported in the news at the time. CC0.
``cems``   Copernicus Emergency Management Service, rapid mapping activations for floods (2012 to now): the events
           for which the European Union had satellites map the damage; many were mapped with Sentinel-1.

Each row is a dictionary: ``id`` ("GDACS:1101522", "DFO:5232", "CEMS:EMSR838"), ``source``, ``name``, ``country``,
``iso3``, ``start``, ``end`` (dates), ``lat``, ``lon``, ``box`` (west, south, east, north) when the source has an
outline, ``deaths``, ``displaced``, ``area_km2``, ``severity`` (text), ``cause``, ``url``. Rows of different databases
that are the same flood (same country, overlapping dates, places within 300 km) are merged into one row whose
``also`` lists the other ids. The death and displacement counts are early reports gathered by the databases: use
them to rank events, and check an official source before you print one on a map.

With Earth Engine the Global Flood Database (Tellman et al. 2021; 913 events, 2000-2018) can be listed too:
``gismaps.sar.gee.gfd_events``.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "gismaps-tutorials/0.1"}
GDACS = "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH"
GDACS_GEOM = "https://www.gdacs.org/gdacsapi/api/polygons/getgeometry"
DFO_GPKG = "https://zenodo.org/api/records/19288171/files/Global_Flood_Records.gpkg/content"
CEMS = "https://mapping.emergency.copernicus.eu/activations/api/activations/?categories=flood&limit=2000"
CEMS_ONE = "https://rapidmapping.emergency.copernicus.eu/backend/dashboard-api/public-activations/?code={code}"
SOURCES = ("gdacs", "dfo", "cems")
CREDITS = {
    "gdacs": "Flood alerts: GDACS (Global Disaster Alert and Coordination System), European Commission JRC and UN OCHA, www.gdacs.org",
    "dfo": "Flood records: DFO Flood Observatory, University of Colorado, Global Flood Records v0.9.0, doi:10.5281/zenodo.19288171 (CC0)",
    "cems": "Activations: Copernicus Emergency Management Service On-Demand Mapping (© European Union, 2012-2026)",
}
FIELDS = ("id", "source", "name", "country", "iso3", "start", "end", "lat", "lon", "box", "deaths", "displaced", "area_km2", "severity", "cause", "url")


def _cache(cache=None) -> Path:
    p = (Path(cache) if cache else Path("gismaps_cache") / "sar") / "events"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _get(url: str, timeout: float = 90) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def _row(**kw) -> dict:
    r = {k: None for k in FIELDS}
    r.update(kw)
    return r


def _iso(country) -> tuple[str, str] | None:
    """(ISO3, name) of a country name or code, through Natural Earth."""
    from .. import boundaries as B

    return B.country_code(country) if country else None


def _iso_of_name(name: str) -> str:
    hit = _iso(str(name).split("(")[0].strip()) if name else None
    return hit[0] if hit else ""


def _years(years) -> tuple[dt.date, dt.date]:
    """(first day, last day) from 2022, (2020, 2024), "2020-2024", ("2022-06-01", "2022-09-30") or None (2015 to today)."""
    today = dt.date.today()
    if years in (None, "", "all"):
        return dt.date(2015, 1, 1), today
    if isinstance(years, (int, float)):
        years = (int(years), int(years))
    if isinstance(years, str):
        years = [p for p in years.replace("–", "-").replace(",", "-").replace(" ", "").split("-") if p] if len(years) <= 11 and years.count("-") <= 1 else [years]
    a, b = years[0], years[-1]
    d0 = dt.date.fromisoformat(str(a)[:10]) if "-" in str(a) else dt.date(int(a), 1, 1)
    d1 = dt.date.fromisoformat(str(b)[:10]) if "-" in str(b) else dt.date(int(b), 12, 31)
    if d1 < d0:
        raise ValueError(f"years: the first must come before the last (got {years!r})")
    if d0.year < 1985:
        raise ValueError("years: the flood records start in 1985")
    return d0, min(d1, today)


# ------------------------------------------------------------------------------------------------------------- GDACS
def gdacs(country=None, years=None, bbox=None, levels=("green", "orange", "red"), cache=None, log=print) -> list[dict]:
    """Flood alerts of GDACS. ``levels`` keeps only some alert levels (("orange", "red") = the larger events)."""
    d0, d1 = _years(years)
    who = _iso(country)
    q = dict(eventlist="FL", fromdate=d0.isoformat(), todate=d1.isoformat(), alertlevel=";".join(levels))
    # (the list is asked for the whole world and filtered here by ISO code: the service's own country filter
    #  accepts some codes and names and silently returns nothing for others)
    fresh = d1 >= dt.date.today() - dt.timedelta(days=30)
    f = _cache(cache) / f"gdacs_world_{d0}_{d1}_{'-'.join(levels)}.json"
    if f.exists() and not fresh:
        feats = json.loads(f.read_text(encoding="utf-8"))
    else:
        feats, page = [], 1
        while page <= 80:
            raw = _get(GDACS + "?" + urllib.parse.urlencode({**q, "pagenumber": page}, safe=";"))
            got = json.loads(raw).get("features", []) if raw.strip() else []
            feats += got
            if len(got) < 100:
                break
            page += 1
        f.write_text(json.dumps(feats), encoding="utf-8")
    out = []
    for ft in feats:
        p = ft["properties"]
        lon, lat = ft["geometry"]["coordinates"][:2]
        if bbox and not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]):
            continue
        if who and who[0] != p.get("iso3") and who[0] not in [c.get("iso3") for c in p.get("affectedcountries") or []]:
            continue
        out.append(_row(id=f"GDACS:{p['eventid']}", source="gdacs", name=p.get("name") or f"Flood in {p.get('country', '')}", country=p.get("country", ""), iso3=p.get("iso3", ""),
                        start=str(p["fromdate"])[:10], end=str(p["todate"])[:10], lat=float(lat), lon=float(lon), severity=str(p.get("alertlevel", "")).lower(),
                        url=(p.get("url") or {}).get("report"), episode=p.get("episodeid"), glide=p.get("glide") or ""))
    return out


def gdacs_box(row: dict) -> tuple | None:
    """The box of the affected area of a GDACS event (one more request), or None."""
    try:
        n = row["id"].split(":")[1]
        doc = json.loads(_get(f"{GDACS_GEOM}?eventtype=FL&eventid={n}&episodeid={row.get('episode') or 1}"))
        for ft in doc.get("features", []):
            if ft.get("properties", {}).get("Class") == "Poly_Affected" and ft.get("bbox"):
                return tuple(float(v) for v in ft["bbox"][:4])
    except Exception:  # noqa: BLE001
        pass
    return None


# --------------------------------------------------------------------------------------------------------------- DFO
def _gpkg_envelope(blob: bytes) -> tuple | None:
    """(west, south, east, north) from the header of a GeoPackage geometry, without any GIS library."""
    import struct

    if not blob or blob[:2] != b"GP":
        return None
    flags = blob[3]
    kind = (flags >> 1) & 7
    if kind == 0:
        return None
    e = "<" if flags & 1 else ">"
    minx, maxx, miny, maxy = struct.unpack(e + "4d", blob[8:40])
    return (minx, miny, maxx, maxy)


def dfo(country=None, years=None, bbox=None, cache=None, log=print) -> list[dict]:
    """Large floods of the DFO Flood Observatory records (1985 to 2023), read from its GeoPackage with ``sqlite3``."""
    import sqlite3

    d0, d1 = _years(years)
    f = _cache(cache) / "Global_Flood_Records_v0.9.0.gpkg"
    if not f.exists():
        log("events: fetching the DFO flood records (4.5 MB, once)")
        f.write_bytes(_get(DFO_GPKG, 240))
    who = _iso(country)
    con = sqlite3.connect(str(f))
    try:
        cols = [r[1] for r in con.execute("PRAGMA table_info(combined_floods)")]
        gcol = next(c for c in cols if c.lower() in ("geom", "geometry"))
        rows = con.execute(f"SELECT ReportNumber, GlideNumber, Country, SubdivisionName, Area, BeginDate, EndDate, NumberOfFatalities, NumberOfDisplaced, MainCause, Severity, {gcol} FROM combined_floods").fetchall()
    finally:
        con.close()
    num = lambda v: (float(str(v).replace(",", "")) if str(v).replace(",", "").replace(".", "", 1).isdigit() else None)  # noqa: E731
    out = []
    for rep, glide, cname, sub, area, beg, end, dead, disp, cause, sev, blob in rows:
        try:
            b, e = dt.date.fromisoformat(str(beg)[:10]), dt.date.fromisoformat(str(end)[:10])
        except ValueError:
            continue
        if e < d0 or b > d1:
            continue
        iso = _iso_of_name(cname)
        if who and iso != who[0] and who[1].lower() not in str(cname).lower():
            continue
        env = _gpkg_envelope(blob)
        if env and not (-180 <= env[0] <= 180 and -180 <= env[2] <= 180 and env[2] - env[0] < 90):
            env = None                                                  # (a few outlines are not wrapped to -180..180)
        if bbox and (env is None or env[2] < bbox[0] or env[0] > bbox[2] or env[3] < bbox[1] or env[1] > bbox[3]):
            continue
        sev_t = {1.0: "large", 1.5: "very large", 2.0: "extreme"}.get(num(sev) or 0, str(sev or ""))
        out.append(_row(id=f"DFO:{rep}", source="dfo", name=f"Flood in {cname}" + (f" ({str(sub)[:60]})" if sub and str(sub) != "None" else ""), country=str(cname), iso3=iso,
                        start=b.isoformat(), end=e.isoformat(), lat=(env[1] + env[3]) / 2 if env else None, lon=(env[0] + env[2]) / 2 if env else None, box=env,
                        deaths=int(num(dead)) if num(dead) is not None else None, displaced=int(num(disp)) if num(disp) is not None else None, area_km2=num(area),
                        severity=sev_t, cause=str(cause or ""), url="https://floodobservatory.colorado.edu/wiki/FloodRecords", glide=str(glide or "")))
    return out


# -------------------------------------------------------------------------------------------------------------- CEMS
def cems(country=None, years=None, bbox=None, cache=None, log=print) -> list[dict]:
    """Flood activations of the Copernicus Emergency Management Service rapid mapping (2012 to now)."""
    d0, d1 = _years(years)
    f = _cache(cache) / f"cems_flood_{dt.date.today().isoformat()[:7]}.json"
    fresh = d1 >= dt.date.today() - dt.timedelta(days=30)
    if f.exists() and not fresh:
        res = json.loads(f.read_text(encoding="utf-8"))
    else:
        res = json.loads(_get(CEMS)).get("results", [])
        f.write_text(json.dumps(res), encoding="utf-8")
    who = _iso(country)
    out = []
    for a in res:
        if not str(a.get("code", "")).startswith("EMSR"):
            continue
        t = dt.date.fromisoformat(str(a.get("activationTime", ""))[:10])
        if not d0 <= t <= d1 + dt.timedelta(days=10):
            continue
        names = [c.get("short_name", "") for c in a.get("countries", [])]
        isos = [_iso_of_name(n) for n in names]
        if who and who[0] not in isos:
            continue
        lon = lat = None
        c = str(a.get("centroid") or "")
        if c.startswith("POINT"):
            lon, lat = (float(v) for v in c[c.index("(") + 1:c.index(")")].split())
        if bbox and (lon is None or not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3])):
            continue
        out.append(_row(id=f"CEMS:{a['code']}", source="cems", name=a.get("name") or f"Flood in {', '.join(names)}", country=", ".join(names), iso3=isos[0] if isos else "",
                        start=(t - dt.timedelta(days=2)).isoformat(), end=(t + dt.timedelta(days=5)).isoformat(), lat=lat, lon=lon, severity="mapped by satellite",
                        url=f"https://rapidmapping.emergency.copernicus.eu/{a['code']}", note="dates: two days before to five days after the activation"))
    return out


def cems_detail(code: str) -> dict | None:
    """The public detail of one activation (areas of interest with their boxes, flooded hectares, sensors), or None
    when it is not public."""
    try:
        doc = json.loads(_get(CEMS_ONE.format(code=code.replace("CEMS:", ""))))
        return (doc.get("results") or [doc])[0] if isinstance(doc, dict) else doc[0]
    except Exception:  # noqa: BLE001
        return None


# -------------------------------------------------------------------------------------------------------- one list
def _km(a: dict, b: dict) -> float:
    if None in (a.get("lat"), a.get("lon"), b.get("lat"), b.get("lon")):
        return 1e9
    p, q = math.radians(a["lat"]), math.radians(b["lat"])
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(b["lon"] - a["lon"]) / 2) ** 2
    return 12742.0 * math.asin(math.sqrt(h))


def _same(a: dict, b: dict) -> bool:
    """Two rows are the same flood: same GLIDE number; or same country, dates that overlap when widened by a week,
    and places within 300 km (or one inside the other's box)."""
    if a["source"] == b["source"]:
        return False
    if a.get("glide") and a.get("glide") == b.get("glide"):
        return True
    if a["iso3"] and b["iso3"] and a["iso3"] != b["iso3"]:
        return False
    pad = dt.timedelta(days=7)
    a0, a1, b0, b1 = (dt.date.fromisoformat(v) for v in (a["start"], a["end"], b["start"], b["end"]))
    if a1 + pad < b0 or b1 + pad < a0:
        return False
    for x, y in ((a, b), (b, a)):
        if x.get("box") and y.get("lat") is not None and x["box"][0] <= y["lon"] <= x["box"][2] and x["box"][1] <= y["lat"] <= x["box"][3]:
            return True
    return _km(a, b) <= 300


def merge(rows: list[dict]) -> list[dict]:
    """Join rows that are the same flood. The kept row is the best described one (DFO, then CEMS, then GDACS red,
    orange, green); it gains the widest dates, any missing numbers and ``also`` = the ids of the others."""
    rank = lambda r: (0 if r["source"] == "dfo" else 1 if r["source"] == "cems" else {"red": 2, "orange": 3}.get(r["severity"], 4))  # noqa: E731
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    order = sorted(range(len(rows)), key=lambda i: rows[i]["start"])
    for ii, i in enumerate(order):
        for j in order[ii + 1:]:
            if (dt.date.fromisoformat(rows[j]["start"]) - dt.date.fromisoformat(rows[i]["end"])).days > 14:
                break
            if _same(rows[i], rows[j]):
                parent[find(i)] = find(j)
    groups: dict = {}
    for i in range(len(rows)):
        groups.setdefault(find(i), []).append(rows[i])
    out = []
    for grp in groups.values():
        grp.sort(key=rank)
        keep = dict(grp[0])
        keep["also"] = [r["id"] for r in grp[1:]]
        keep["sources"] = sorted({r["source"] for r in grp})
        for r in grp[1:]:
            for k in ("deaths", "displaced", "area_km2", "box", "lat", "lon", "cause"):
                if keep.get(k) in (None, "") and r.get(k) not in (None, ""):
                    keep[k] = r[k]
        sev = [r["severity"] for r in grp if r["source"] == "gdacs"]
        if sev:
            keep["alert"] = next(s for s in ("red", "orange", "green") if s in sev)
        out.append(keep)
    out.sort(key=lambda r: (r["start"], r["id"]))
    return out


def events(country=None, years=None, bbox=None, sources=SOURCES, min_level: str = "green", merged: bool = True, cache=None, log=print) -> list[dict]:
    """The flood events of a country, a box or the world in a period, from the open databases, oldest first.

    Parameters
    ----------
    country : name or ISO code (None = everywhere; then give ``bbox`` or a short period)
    years : a year, (first, last), "2020-2024" or two dates; None = 2015 to today (the Sentinel-1 years)
    bbox : (west, south, east, north); keeps events whose point or outline touches it
    sources : any of "gdacs", "dfo", "cems"
    min_level : "green" (every alert), "orange" or "red": the smallest GDACS alert level kept
    merged : join the rows of different databases that are the same flood

    A database that does not answer is skipped with one line in the log; the others are still listed."""
    if country and not _iso(country):
        raise ValueError(f"no country named {country!r} (give a name such as \"Bangladesh\" or a code such as BGD)")
    bad = [s for s in sources if s not in SOURCES]
    if bad:
        raise ValueError(f"sources must be any of {', '.join(SOURCES)} (got {bad})")
    levels = {"green": ("green", "orange", "red"), "orange": ("orange", "red"), "red": ("red",)}.get(str(min_level).lower())
    if not levels:
        raise ValueError(f"min_level must be green, orange or red (got {min_level!r})")
    rows = []
    for s in sources:
        try:
            got = gdacs(country, years, bbox, levels, cache, log) if s == "gdacs" else dfo(country, years, bbox, cache, log) if s == "dfo" else cems(country, years, bbox, cache, log)
            rows += got
        except Exception as e:  # noqa: BLE001
            log(f"events: {s} did not answer ({type(e).__name__}: {str(e)[:100]}); listed without it")
    return merge(rows) if merged else sorted(rows, key=lambda r: (r["start"], r["id"]))


def table(rows: list[dict], most: int = 60) -> str:
    """The rows as a text table (for a notebook or the command line)."""
    out = [f"{'#':>3}  {'id':<16} {'start':<10} {'end':<10} {'country':<22} {'level':<19} {'dead':>6} {'displaced':>10}  name"]
    for i, r in enumerate(rows[:most]):
        lev = " / ".join(v for v in dict.fromkeys((r.get("severity") or "", r.get("alert") or "")) if v)
        out.append(f"{i:>3}  {r['id']:<16} {r['start']:<10} {r['end']:<10} {str(r['country'])[:22]:<22} {str(lev)[:19]:<19} "
                   f"{'' if r.get('deaths') is None else format(r['deaths'], ','):>6} {'' if r.get('displaced') is None else format(r['displaced'], ','):>10}  {str(r['name'])[:60]}")
    if len(rows) > most:
        out.append(f"... and {len(rows) - most} more")
    return "\n".join(out)


def get(event_id: str, cache=None, log=print) -> dict:
    """One event by its id ("GDACS:1101522", "DFO:5232", "CEMS:EMSR838")."""
    src, _, key = str(event_id).partition(":")
    src = src.lower()
    if src == "dfo":
        hit = [r for r in dfo(None, (1985, dt.date.today().year), cache=cache, log=log) if r["id"] == f"DFO:{key}"]
    elif src == "cems":
        hit = [r for r in cems(None, (2012, dt.date.today().year), cache=cache, log=log) if r["id"] == f"CEMS:{key}"]
    elif src == "gdacs":
        doc = json.loads(_get(f"https://www.gdacs.org/gdacsapi/api/events/geteventdata?eventtype=FL&eventid={key}"))
        p = doc["properties"]
        lon, lat = doc["geometry"]["coordinates"][:2]
        hit = [_row(id=f"GDACS:{key}", source="gdacs", name=p.get("name", ""), country=p.get("country", ""), iso3=p.get("iso3", ""), start=str(p["fromdate"])[:10], end=str(p["todate"])[:10],
                    lat=float(lat), lon=float(lon), severity=str(p.get("alertlevel", "")).lower(), url=(p.get("url") or {}).get("report"), episode=p.get("episodeid"))]
    else:
        raise ValueError(f"an event id looks like GDACS:1101522, DFO:5232 or CEMS:EMSR838 (got {event_id!r})")
    if not hit:
        raise ValueError(f"no event {event_id!r} in the {src.upper()} list")
    return hit[0]


def windows(ev: dict, before_days: int = 60, gap_days: int = 5, after_days: int = 12) -> tuple[tuple[str, str], tuple[str, str]]:
    """The two date windows for an event: the reference (``before_days`` long, ending ``gap_days`` before the event
    starts) and the search for the flood (from the start to ``after_days`` after the end; Sentinel-1 returns every
    6 to 12 days, so a few days more than the event are needed to catch a pass)."""
    a, b = dt.date.fromisoformat(ev["start"]), dt.date.fromisoformat(ev["end"])
    return ((a - dt.timedelta(days=before_days + gap_days)).isoformat(), (a - dt.timedelta(days=gap_days)).isoformat()), (a.isoformat(), min(b + dt.timedelta(days=after_days), dt.date.today()).isoformat())


def box_of(ev: dict, radius_km: float = 75.0, most_deg: float = 3.0) -> tuple:
    """A map box for an event: its outline when the database has one and it is not too large; the box of the GDACS
    affected area; else a square of ``radius_km`` round its point."""
    b = ev.get("box")
    if not b and ev["source"] == "gdacs":
        b = gdacs_box(ev)
    if b and max(b[2] - b[0], b[3] - b[1]) <= most_deg:
        return tuple(b)
    if b:
        lat, lon = (b[1] + b[3]) / 2, (b[0] + b[2]) / 2
        if ev.get("lat") is not None and b[0] <= ev["lon"] <= b[2] and b[1] <= ev["lat"] <= b[3]:
            lat, lon = ev["lat"], ev["lon"]
    elif ev.get("lat") is not None:
        lat, lon = ev["lat"], ev["lon"]
    else:
        raise ValueError(f"event {ev['id']} has no place: give country=, lat=/lon= or box= yourself")
    dy = radius_km / 110.574
    dx = radius_km / (111.320 * math.cos(math.radians(lat)))
    return (lon - dx, lat - dy, lon + dx, lat + dy)
