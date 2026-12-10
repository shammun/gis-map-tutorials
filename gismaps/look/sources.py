"""gismaps.look.sources: the data of the Map Studio scenes, as plain arrays.

Each loader reads a reduced input that ships with the repository (``data/themes``, ``data/tracks``,
``data/gis_styles``; found or downloaded by ``gismaps.data``), or fetches a small public table that needs no key
(World Bank indicators, the NSIDC Sea Ice Index), cached in ``$GISMAPS_WORK/look`` (default ``./gismaps_work/look``).
Every loader returns a dict that carries its ``credit`` line: keep it on the map.
"""
from __future__ import annotations

import json
import os
import shutil
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np

from .. import data as D

UA = {"User-Agent": "gismaps-tutorials/0.1"}
NE_CREDIT = "Land, coast and borders: Natural Earth (public domain)"


# ------------------------------------------------------------------------------------------------ cache and downloads
def work() -> Path:
    """The cache folder (``$GISMAPS_WORK/look``, default ``./gismaps_work/look``)."""
    p = Path(os.environ.get("GISMAPS_WORK", "gismaps_work")) / "look"
    p.mkdir(parents=True, exist_ok=True)
    return p


def fetch(url: str, name: str, need_mb: float = 2.0, log=print, tries: int = 3, timeout: float = 120) -> Path:
    """Download ``url`` once into the cache as ``name`` and return the path. Stops if less than 2 GB
    (``$GISMAPS_MIN_FREE_GB``) would stay free on the drive of the cache."""
    p = work() / name
    if p.is_file() and p.stat().st_size > 0:
        return p
    p.parent.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(p.parent).free
    floor = float(os.environ.get("GISMAPS_MIN_FREE_GB", "2")) * 1024 ** 3
    if free - need_mb * 1e6 < floor:
        raise OSError(f"not enough free space to download {name}: {free / 1e9:.1f} GB free")
    tmp, err = p.with_name(p.name + ".part"), None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            tmp.replace(p)
            return p
        except Exception as e:  # noqa: BLE001
            err = e
            tmp.unlink(missing_ok=True)
            if getattr(e, "code", None) == 404:
                break
            time.sleep(2 + 3 * k)
    raise OSError(f"could not download {name} from {url} ({err})")


def parse_years(text, lo: int, hi: int) -> tuple[int, int]:
    """"2000-2023" (or "2000", or (2000, 2023)) -> (first, last), kept inside lo..hi."""
    if text in (None, "", "all", "auto"):
        return lo, hi
    if isinstance(text, (tuple, list)):
        a, b = int(text[0]), int(text[-1])
    else:
        parts = str(text).replace("–", "-").replace(":", "-").replace(" ", "").split("-")
        a, b = int(parts[0]), int(parts[-1])
    a, b = max(lo, min(a, b)), min(hi, max(a, b))
    if a > b:
        raise ValueError(f"the years {text!r} are outside {lo}-{hi}")
    return a, b


def auto_box(lon, lat, pad: float = 0.12, min_span: float = 8.0) -> tuple[float, float, float, float]:
    """A map box (west, east, south, north) around points, also when they straddle the date line (east > 180)."""
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    ang = np.radians(lon)
    centre = np.degrees(np.arctan2(np.nanmean(np.sin(ang)), np.nanmean(np.cos(ang))))
    lu = (lon - centre + 180) % 360 - 180 + centre
    w, e, s, n = np.nanmin(lu), np.nanmax(lu), np.nanmin(lat), np.nanmax(lat)
    dx, dy = max(e - w, min_span), max(n - s, min_span * 0.6)
    cx, cy = (w + e) / 2, (s + n) / 2
    w, e = cx - dx / 2 * (1 + pad * 2), cx + dx / 2 * (1 + pad * 2)
    s, n = max(-88.0, cy - dy / 2 * (1 + pad * 2)), min(88.0, cy + dy / 2 * (1 + pad * 2))
    return float(w), float(e), float(s), float(n)


# ------------------------------------------------------------------------------------------------------------ animals
ANIMALS = {
    "humpback_whales": dict(name="Humpback whales", one="whale", icon="whale", where="from the Antarctic ice edge towards the tropics",
                            credit="Whale positions: Andrews-Goff et al. 2023, Movebank Data Repository, doi:10.5441/001/1.294 (CC0 1.0)"),
    "ospreys": dict(name="Ospreys", one="osprey", icon="bird", where="between North and South America",
                    credit="Osprey positions: Martell and Douglas 2019, Movebank Data Repository, doi:10.5441/001/1.sv6335t3 (CC0 1.0)"),
    "turkey_vultures": dict(name="Turkey vultures", one="vulture", icon="bird", where="across the Americas",
                            credit="Vulture positions: Bildstein, Barber and Bechard 2014, Movebank Data Repository, doi:10.5441/001/1.46ft1k05 (CC0 1.0)"),
}


@lru_cache(maxsize=4)
def animals(dataset: str) -> dict:
    """Daily positions of tagged animals: ``tracks`` = list of dict(name, lon, lat, day (days since 1970-01-01))."""
    if dataset not in ANIMALS:
        raise ValueError(f"dataset must be one of {', '.join(ANIMALS)} (got {dataset!r})")
    f = np.load(D.path("themes", f"animals_{dataset}.npz"))
    tracks = []
    for i in range(int(f["animal"].max()) + 1):
        m = f["animal"] == i
        if m.sum() >= 5:
            o = np.argsort(f["day"][m])
            tracks.append(dict(name=str(f["names"][i]), lon=f["lon"][m][o].astype(float), lat=f["lat"][m][o].astype(float),
                               day=f["day"][m][o].astype(int)))
    return dict(tracks=tracks, **ANIMALS[dataset])


# ----------------------------------------------------------------------------------------------------------- cyclones
AREAS = {
    "bay_of_bengal": ("the Bay of Bengal", (77.0, 101.0, 3.0, 28.0)),
    "arabian_sea": ("the Arabian Sea", (47.0, 79.0, 3.0, 29.0)),
    "north_atlantic": ("the North Atlantic", (-102.0, -8.0, 6.0, 56.0)),
    "west_pacific": ("the western North Pacific", (98.0, 182.0, 0.0, 52.0)),
    "east_pacific": ("the eastern North Pacific", (-162.0, -78.0, 4.0, 42.0)),
    "south_indian": ("the South Indian Ocean", (28.0, 112.0, -42.0, 2.0)),
    "australia": ("the seas around Australia", (98.0, 182.0, -42.0, 0.0)),
    "south_pacific": ("the South Pacific", (148.0, 232.0, -42.0, 0.0)),
}
IBTRACS_CREDIT = "Storm tracks: IBTrACS v04r01, NOAA NCEI (Knapp et al. 2010)"


@lru_cache(maxsize=1)
def _ibtracs() -> dict:
    f = np.load(D.path("tracks", "ibtracs_since1980.npz"))
    tid = f["tid"]
    cut = np.r_[0, np.nonzero(np.diff(tid))[0] + 1, len(tid)]
    return dict(cut=cut, lat=f["lat"] / 100.0, lon=f["lon"] / 100.0, time=f["time"].astype(np.int64), wind=f["value"] / 10.0,
                names=[str(s) for s in f["names"]], tid=tid)


def _minutes(t) -> np.ndarray:
    return np.datetime64("1970-01-01T00:00") + np.asarray(t).astype("timedelta64[m]")


def cyclones(area: str = "bay_of_bengal", years=None, min_wind: float = 34.0) -> dict:
    """Tropical-cyclone tracks that pass through an area.

    Returns dict(tracks=[dict(name, year, lon, lat, wind (knots), time (datetime64[m]), peak)], box, place, credit).
    A storm counts if at least one of its positions inside the box has a wind of ``min_wind`` knots or more.
    """
    if area not in AREAS:
        raise ValueError(f"area must be one of {', '.join(AREAS)} (got {area!r})")
    d = _ibtracs()
    place, box = AREAS[area]
    w, e, s, n = box
    y0, y1 = parse_years(years, 1980, 2100)
    lonc = (w + e) / 2
    out = []
    for i in range(len(d["cut"]) - 1):
        a, b = d["cut"][i], d["cut"][i + 1]
        parts = d["names"][d["tid"][a]].split("|")
        year = int(parts[3])
        if not y0 <= year <= y1 or b - a < 3:
            continue
        lon, lat, wind = d["lon"][a:b], d["lat"][a:b], d["wind"][a:b]
        lu = (lon - lonc + 180) % 360 - 180 + lonc
        inside = (lu >= w) & (lu <= e) & (lat >= s) & (lat <= n) & (wind >= min_wind)
        if not inside.any():
            continue
        out.append(dict(name=parts[0], year=year, basin=parts[2], lon=lon, lat=lat, wind=wind, time=_minutes(d["time"][a:b]),
                        peak=float(np.nanmax(wind))))
    if not out:
        raise ValueError(f"no storm of {min_wind:g} knots or more in {place} in {y0}-{y1}")
    return dict(tracks=out, box=box, place=place, credit=IBTRACS_CREDIT, years=(max(y0, out[0]["year"]), min(y1, out[-1]["year"])))


def storm(name: str, year: int | None = None) -> dict:
    """One named storm: dict(name, year, lon, lat, wind (knots), time, basin, credit). Without a year, the newest
    storm of that name."""
    d = _ibtracs()
    key = str(name).strip().lower()
    hits = [i for i, s in enumerate(d["names"]) if s.split("|")[0].lower() == key and (year is None or int(s.split("|")[3]) == int(year))]
    if not hits:
        raise ValueError(f"no storm named {name!r}{'' if year is None else f' in {year}'} since 1980 in IBTrACS")
    i = hits[-1]
    k = int(np.searchsorted(d["tid"][d["cut"][:-1]], i))
    a, b = d["cut"][k], d["cut"][k + 1]
    parts = d["names"][i].split("|")
    return dict(name=parts[0], year=int(parts[3]), basin=parts[2], lon=d["lon"][a:b], lat=d["lat"][a:b], wind=d["wind"][a:b],
                time=_minutes(d["time"][a:b]), credit=IBTRACS_CREDIT)


def storm_names(since: int = 2000, min_wind: float = 96.0) -> list[str]:
    """Names of strong storms ("Amphan 2020", ...) for a menu: peak wind of ``min_wind`` knots or more since ``since``."""
    d = _ibtracs()
    out = []
    for k in range(len(d["cut"]) - 1):
        a, b = d["cut"][k], d["cut"][k + 1]
        parts = d["names"][d["tid"][a]].split("|")
        if parts[0] != "unnamed" and int(parts[3]) >= since and np.nanmax(d["wind"][a:b]) >= min_wind:
            out.append(f"{parts[0]} {parts[3]}")
    return out


# ------------------------------------------------------------------------------------------------- air trajectories
def air() -> dict:
    """Five-day back trajectories of the air arriving over Dhaka at 925 hPa, June to September 2018-2022.

    Returns dict(lon (n, 121), lat (n, 121), start (datetime64 of arrival), place, credit); column 0 is five days
    before the arrival, the last column is Dhaka."""
    f = np.load(D.path("tracks", "air_+23.81_+90.41_925hPa_5d_back_2018_2022_m6-9_6h.npz"))
    meta = json.loads(str(f["meta"]))
    n = len(f["names"])
    lon = (f["lon"] / 100.0).reshape(n, -1)
    lat = (f["lat"] / 100.0).reshape(n, -1)
    when = np.array([np.datetime64(str(s) + ":00") for s in f["names"]])
    return dict(lon=lon, lat=lat, when=when, place="Dhaka", at=(90.41, 23.81), credit=meta["credit"])


# --------------------------------------------------------------------------------------------------------- population
CITIES = {
    "BGD": [("Dhaka", 23.76, 90.39), ("Chattogram", 22.34, 91.83), ("Khulna", 22.82, 89.55), ("Rajshahi", 24.37, 88.60),
            ("Sylhet", 24.90, 91.87), ("Barishal", 22.70, 90.37), ("Rangpur", 25.75, 89.25), ("Mymensingh", 24.75, 90.41),
            ("Cumilla", 23.46, 91.18), ("Bogura", 24.85, 89.37), ("Jashore", 23.17, 89.21), ("Cox's Bazar", 21.44, 91.98)],
    "NGA": [("Lagos", 6.52, 3.38), ("Kano", 12.00, 8.52), ("Ibadan", 7.38, 3.90), ("Abuja", 9.07, 7.48), ("Port Harcourt", 4.82, 7.03),
            ("Benin City", 6.34, 5.62), ("Kaduna", 10.52, 7.44), ("Maiduguri", 11.85, 13.16), ("Onitsha", 6.15, 6.79),
            ("Enugu", 6.45, 7.50), ("Jos", 9.92, 8.89), ("Sokoto", 13.06, 5.24)],
}
COUNTRY_NAMES = {"BGD": "Bangladesh", "NGA": "Nigeria"}


@lru_cache(maxsize=2)
def population(country: str = "BGD", radius_km: float = 15.0) -> dict:
    """People per cell of a country at twelve epochs (GHS-POP), and the people within ``radius_km`` of its cities.

    Returns dict(density (epoch, y, x) people per km2, lon, lat, epochs, inside, cities=[(name, lat, lon)],
    city_people (city, epoch), box, name, credit)."""
    code = str(country).upper()
    if code not in CITIES:
        raise ValueError(f"country must be one of {', '.join(CITIES)} (got {country!r})")
    f = np.load(D.path("themes", f"population_{code}.npz"))
    people = (f["code"].astype(np.float32) / 40.0) ** 2
    lat, lon = f["lat"].astype(float), f["lon"].astype(float)
    dy = abs(lat[1] - lat[0]) * 111.2
    dx = abs(lon[1] - lon[0]) * 111.2 * np.cos(np.radians(lat))
    area = (dy * dx)[None, :, None]
    cp = np.zeros((len(CITIES[code]), len(f["epochs"])))
    LON, LAT = np.meshgrid(lon, lat)
    for i, (_, cla, clo) in enumerate(CITIES[code]):
        dist = np.hypot((LON - clo) * 111.2 * np.cos(np.radians(cla)), (LAT - cla) * 111.2)
        cp[i] = people[:, dist <= radius_km].sum(axis=1)
    return dict(density=people / area, lon=lon, lat=lat, epochs=f["epochs"].astype(int), inside=f["inside"], cities=CITIES[code],
                city_people=cp, box=tuple(float(v) for v in f["box"]), name=COUNTRY_NAMES[code], radius_km=radius_km,
                credit="Population: GHS-POP R2023A, European Commission Joint Research Centre (CC BY 4.0); 2025 and 2030 are projections")


# ------------------------------------------------------------------------------------------------------------ economy
INDICATORS = {
    "electricity": ("EG.ELC.ACCS.ZS", "People with electricity", "% of people", (0, 100)),
    "internet": ("IT.NET.USER.ZS", "People using the internet", "% of people", (0, 100)),
    "life_expectancy": ("SP.DYN.LE00.IN", "Life expectancy at birth", "years", (40, 85)),
    "urban": ("SP.URB.TOTL.IN.ZS", "People living in towns and cities", "% of people", (0, 100)),
    "gdp_per_capita": ("NY.GDP.PCAP.PP.KD", "Income per person (GDP, PPP, constant 2021 $)", "$ per person", (0, 60000)),
}
REGIONS = {
    "africa": ("Africa", (-20.0, 53.0, -36.0, 38.0), "Africa"),
    "south_asia": ("South Asia", (59.0, 101.0, 3.0, 40.0), "Asia"),
    "southeast_asia": ("South-East Asia", (90.0, 142.0, -12.0, 29.0), "Asia"),
    "europe": ("Europe", (-12.0, 42.0, 34.0, 72.0), "Europe"),
    "south_america": ("South America", (-84.0, -32.0, -56.0, 14.0), "South America"),
    "middle_east": ("the Middle East", (24.0, 65.0, 11.0, 43.0), "Asia"),
}


def economy(indicator: str = "electricity", region: str = "africa", years=None, log=print) -> dict:
    """One World Bank indicator for the countries of a region.

    Returns dict(codes, names, geoms, years, values (country, year; gaps filled along time), label, unit, limits, box,
    place, credit). The table is fetched once from the World Bank API (no key) and cached."""
    from . import mapkit

    if indicator not in INDICATORS:
        raise ValueError(f"indicator must be one of {', '.join(INDICATORS)} (got {indicator!r})")
    if region not in REGIONS:
        raise ValueError(f"region must be one of {', '.join(REGIONS)} (got {region!r})")
    code, label, unit, limits = INDICATORS[indicator]
    p = fetch(f"https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=20000&date=1990:2030",
              f"worldbank/{code}.json", 4, log)
    rows = json.loads(p.read_text(encoding="utf-8"))[1]
    table: dict[str, dict[int, float]] = {}
    for r in rows:
        if r.get("value") is not None and r.get("countryiso3code"):
            table.setdefault(r["countryiso3code"], {})[int(r["date"])] = float(r["value"])
    have = sorted({y for v in table.values() for y in v})
    y0, y1 = parse_years(years, 2000, have[-1])
    yrs = np.arange(y0, y1 + 1)
    place, box, continent = REGIONS[region]
    w, e, s, n = box
    codes, names, geoms, vals = [], [], [], []
    for iso, name, geom, cont in mapkit.countries("50m"):
        c = geom.representative_point()
        if cont != continent or not (w <= c.x <= e and s <= c.y <= n) or iso not in table:
            continue
        ys = sorted(table[iso])
        if len(ys) < 2 or ys[0] > y0 + 6 or ys[-1] < y1 - 6:
            continue
        codes.append(iso)
        names.append(name)
        geoms.append(geom)
        vals.append(np.interp(yrs, ys, [table[iso][q] for q in ys]))
    if len(codes) < 3:
        raise ValueError(f"too few countries with {label.lower()} in {place} for {y0}-{y1}")
    short = {"Democratic Republic of the Congo": "DR Congo", "Republic of the Congo": "Congo", "Central African Republic": "C. African Rep.",
             "United Republic of Tanzania": "Tanzania", "Equatorial Guinea": "Eq. Guinea", "Côte d'Ivoire": "Côte d'Ivoire",
             "Republic of Congo": "Congo", "Democratic Republic of Congo": "DR Congo", "Kingdom of eSwatini": "Eswatini",
             "eSwatini": "Eswatini", "Dem. Rep. Congo": "DR Congo", "Central African Rep.": "C. African Rep.",
             "S. Sudan": "South Sudan", "São Tomé and Principe": "São Tomé & P."}
    names = [short.get(nm, nm) for nm in names]
    return dict(codes=codes, names=names, geoms=geoms, years=yrs, values=np.array(vals), label=label, unit=unit, limits=limits,
                box=box, place=place, credit=f"{label}: World Bank, World Development Indicators, {code} (CC BY 4.0)")


# ------------------------------------------------------------------------------------------------------------- vortex
WINTERS = {2017: "2017/18", 2019: "2019/20", 2020: "2020/21"}


@lru_cache(maxsize=3)
def vortex(winter: int = 2020) -> dict:
    """The 10 hPa level north of the Equator, daily, 1 November to 31 March.

    Returns dict(z (day, lat, lon) km, t deg C, u60 (day) m/s: the west-to-east wind around 60 N, lat, lon, day, label,
    credit)."""
    winter = int(winter)
    if winter not in WINTERS:
        raise ValueError(f"winter must be one of {', '.join(str(k) for k in WINTERS)} (the year it starts; got {winter!r})")
    f = np.load(D.path("themes", f"vortex_{winter}_10hPa.npz"))
    return dict(z=f["z"].astype(np.float32) / 1000.0, t=f["t"].astype(np.float32) / 100.0, u60=f["u60"].astype(float),
                lat=f["lat"].astype(float), lon=f["lon"].astype(float), day=f["day"].astype("datetime64[D]"), label=WINTERS[winter],
                credit="10 hPa fields: ERA5 reanalysis, Copernicus Climate Change Service / ECMWF (contains modified Copernicus "
                       "Climate Change Service information), via WeatherBench 2")


# ------------------------------------------------------------------------------------------------------------- quakes
QUAKE_REGIONS = {
    "world": ("the world", (-30.0, 330.0, -62.0, 78.0)),
    "pacific_rim": ("the Pacific rim", (95.0, 295.0, -60.0, 66.0)),
    "south_asia": ("South Asia", (59.0, 101.0, 3.0, 40.0)),
    "mediterranean": ("the Mediterranean and the Middle East", (-10.0, 65.0, 22.0, 48.0)),
    "americas": ("the Americas", (-130.0, -30.0, -58.0, 62.0)),
}


def quakes(region: str = "world", years=None, min_mag: float = 6.0) -> dict:
    """Earthquakes of magnitude ``min_mag`` and above since 1960 in a region.

    Returns dict(lon, lat, mag, depth (km), time (datetime64[s]), place (names of the magnitude 7+ ones, "" otherwise),
    box, where, credit)."""
    if region not in QUAKE_REGIONS:
        raise ValueError(f"region must be one of {', '.join(QUAKE_REGIONS)} (got {region!r})")
    f = np.load(D.path("themes", "quakes_m55_1960.npz"))
    when = np.datetime64("1970-01-01T00:00:00") + f["time"].astype("timedelta64[s]")
    yr = when.astype("datetime64[Y]").astype(int) + 1970
    y0, y1 = parse_years(years, 1960, int(yr.max()))
    where, box = QUAKE_REGIONS[region]
    w, e, s, n = box
    lonc = (w + e) / 2
    lu = (f["lon"] - lonc + 180) % 360 - 180 + lonc
    place = np.full(len(yr), "", dtype=object)
    place[f["big"]] = [str(p) for p in f["place"]]
    m = (f["mag"] >= min_mag - 1e-6) & (yr >= y0) & (yr <= y1) & (lu >= w) & (lu <= e) & (f["lat"] >= s) & (f["lat"] <= n)
    if m.sum() < 5:
        raise ValueError(f"fewer than 5 earthquakes of magnitude {min_mag:g}+ in {where} in {y0}-{y1}")
    o = np.argsort(when[m])
    return dict(lon=f["lon"][m][o].astype(float), lat=f["lat"][m][o].astype(float), mag=f["mag"][m][o].astype(float),
                depth=f["depth"][m][o].astype(float), time=when[m][o], place=place[m][o], box=box, where=where, years=(y0, y1),
                credit="Earthquakes: ANSS Comprehensive Earthquake Catalog (ComCat), U.S. Geological Survey (public domain)")


# -------------------------------------------------------------------------------------------------------------- river
@lru_cache(maxsize=1)
def river() -> dict:
    """The Jamuna's dry-season water, one mask a year from Sentinel-2.

    Returns dict(water (year, y, x) bool, years, res_m, rgb (the newest true-colour picture), place, credit)."""
    f = D.load_npz("jamuna_s2")
    shape = tuple(int(v) for v in f["shape"])
    water = np.unpackbits(f["river"], count=int(np.prod(shape))).reshape(shape).astype(bool)
    return dict(water=water, years=f["year"].astype(int), res_m=float(f["res_m"]), rgb=f["rgb_latest"],
                place="The Jamuna (Brahmaputra), Bangladesh, 24.5-25.0°N", credit=str(f["source"]))


# ----------------------------------------------------------------------------------------------------------- pressure
@lru_cache(maxsize=1)
def ciaran() -> dict:
    """Storm Ciarán, 1-2 November 2023: hourly sea-level pressure (hPa) and 10-m wind speed (m/s) from ERA5.

    Returns dict(msl (time, lat, lon), speed, lon, lat, time (datetime64[h]), credit)."""
    f = D.load_npz("ciaran")
    u, v = f["u10_cms"] / 100.0, f["v10_cms"] / 100.0
    return dict(msl=f["msl_hpa10"] / 10.0, speed=np.hypot(u, v), lon=f["lon"].astype(float), lat=f["lat"].astype(float),
                time=np.array([np.datetime64(str(s)) for s in f["time"]]), name="Storm Ciarán",
                credit="Pressure and wind: ERA5 hourly single levels, Copernicus Climate Change Service / ECMWF "
                       "(contains modified Copernicus Climate Change Service information)")


# ------------------------------------------------------------------------------------------------------------ sea ice
NSIDC = "https://noaadata.apps.nsidc.org/NOAA/G02135"
ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _tiff_u16(path) -> np.ndarray:
    """Read an uncompressed 16-bit single-band TIFF (the Sea Ice Index pictures) with numpy alone."""
    import struct

    b = Path(path).read_bytes()
    e = "<" if b[:2] == b"II" else ">"
    (off,) = struct.unpack(e + "I", b[4:8])
    (n,) = struct.unpack(e + "H", b[off:off + 2])
    tag = {}
    for i in range(n):
        code, typ, cnt = struct.unpack(e + "HHI", b[off + 2 + 12 * i: off + 10 + 12 * i])
        raw = b[off + 10 + 12 * i: off + 14 + 12 * i]
        size, fmt = {1: (1, "B"), 3: (2, "H"), 4: (4, "I")}.get(typ, (0, ""))
        if not size:
            continue
        if size * cnt > 4:
            (o,) = struct.unpack(e + "I", raw)
            raw = b[o:o + size * cnt]
        tag[code] = struct.unpack(e + fmt * cnt, raw[: size * cnt])
    if tag.get(259, (1,))[0] != 1 or tag.get(258, (16,))[0] != 16:
        raise ValueError(f"{Path(path).name} is not an uncompressed 16-bit TIFF")
    w, h = tag[256][0], tag[257][0]
    data = b"".join(b[o:o + c] for o, c in zip(tag[273], tag[279]))
    return np.frombuffer(data, dtype=e + "u2", count=w * h).reshape(h, w)


def _ice_grid():
    """Longitude and latitude of the centres of the 304 x 448 cells of the NSIDC northern grid (25 km)."""
    from pyproj import Transformer

    x = -3850.0 + 25.0 * (np.arange(304) + 0.5)
    y = 5850.0 - 25.0 * (np.arange(448) + 0.5)
    X, Y = np.meshgrid(x * 1000.0, y * 1000.0)
    tr = Transformer.from_crs("EPSG:3411", "EPSG:4326", always_xy=True)
    return tr.transform(X, Y)


def sea_ice(month: int = 9, years=None, log=print) -> dict:
    """Arctic sea ice: the monthly extent table (all months) and the ice concentration of one month for each year.

    Returns dict(years, conc (year, lat, lon) 0..1 on a regular 0.5 degree grid north of 50 N (NaN = land or no data),
    lon, lat, extent (year, 12) million km2, month, credit). Small files from the NSIDC Sea Ice Index (no key)."""
    from scipy.interpolate import NearestNDInterpolator

    month = int(month)
    if not 1 <= month <= 12:
        raise ValueError("month is 1 to 12")
    table = {}
    for mth in range(1, 13):
        p = fetch(f"{NSIDC}/north/monthly/data/N_{mth:02d}_extent_v4.0.csv", f"seaice/N_{mth:02d}_extent_v4.0.csv", 1, log)
        for line in p.read_text(encoding="utf-8").splitlines()[1:]:
            c = [q.strip() for q in line.split(",")]
            try:
                if float(c[4]) > 0:
                    table.setdefault(int(c[0]), {})[mth] = float(c[4])
            except (ValueError, IndexError):
                continue
    have = sorted(y for y in table if month in table[y])
    y0, y1 = parse_years(years, 1979, have[-1])
    yrs = [y for y in have if y0 <= y <= y1]
    glon, glat = _ice_grid()
    lat = np.arange(89.75, 50.0, -0.5)
    lon = np.arange(-179.75, 180.0, 0.5)
    LON, LAT = np.meshgrid(lon, lat)
    pts = np.c_[(90 - glat.ravel()) * np.sin(np.radians(glon.ravel())), (90 - glat.ravel()) * np.cos(np.radians(glon.ravel()))]
    want = np.c_[(90 - LAT.ravel()) * np.sin(np.radians(LON.ravel())), (90 - LAT.ravel()) * np.cos(np.radians(LON.ravel()))]
    index = NearestNDInterpolator(pts, np.arange(len(pts)))(want).astype(int)
    conc, kept = [], []
    for y in yrs:
        name = f"N_{y}{month:02d}_concentration_v4.0.tif"
        try:
            p = fetch(f"{NSIDC}/north/monthly/geotiff/{month:02d}_{ABBR[month - 1]}/{name}", f"seaice/{name}", 1, log)
        except OSError:
            continue
        a = _tiff_u16(p).astype(np.float32)
        if a.shape != (448, 304):
            continue
        c = np.where(a <= 1000, a / 1000.0, np.where(a == 2510, -1.0, np.nan))       # -1 marks the pole hole
        c = c.ravel()[index].reshape(LAT.shape)
        hole = c < 0                                                                  # no data at the pole: the satellites do not see it
        if hole.any():
            ring = (LAT > 82) & np.isfinite(c) & ~hole
            c[hole] = float(c[ring].mean()) if ring.any() else 1.0                    # filled with the ice cover around it
        conc.append(c)
        kept.append(y)
    if len(kept) < 3:
        raise ValueError("fewer than three years of sea-ice pictures could be read")
    ext = np.array([[table[y].get(mth, np.nan) for mth in range(1, 13)] for y in kept])
    return dict(years=np.array(kept), conc=np.array(conc), lon=lon, lat=lat, extent=ext, month=month,
                credit="Sea ice: Sea Ice Index, Version 4 (G02135), NSIDC / NOAA (Fetterer et al.)")
