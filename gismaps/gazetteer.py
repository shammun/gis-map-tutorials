"""gismaps.gazetteer: the countries and the cities the explorers offer in their lists.

``countries()``          every country of Natural Earth: ISO code, English name, the box of its main part, the round cap
                         that holds it (centre and angular radius, for the glass stack), the capital and its time zone
``country("Kenya")``     one of them, from a name or a three-letter code
``cities("Kenya")``      its cities and towns (Natural Earth populated places), largest first
``regions()``            larger named regions (South Asia, East Africa, Europe ...) as round caps
``nearest_city(lat, lon)``  the listed city nearest to a point

The two small files (``data/gazetteer/countries.json`` and ``places.json.gz``) are made by ``tools/build_gazetteer.py``
from Natural Earth (public domain) and ship with the repository.
"""
from __future__ import annotations

import gzip
import json
import unicodedata
from functools import lru_cache

import numpy as np

from . import data as _data

GROUP = "gazetteer"

#: other spellings people type -> ISO code
ALIASES = {"usa": "USA", "us": "USA", "united states": "USA", "america": "USA", "uk": "GBR", "britain": "GBR", "great britain": "GBR",
           "england": "GBR", "burma": "MMR", "south korea": "KOR", "korea": "KOR", "north korea": "PRK", "russia": "RUS",
           "vietnam": "VNM", "viet nam": "VNM", "laos": "LAO", "iran": "IRN", "syria": "SYR", "tanzania": "TZA", "bolivia": "BOL",
           "venezuela": "VEN", "ivory coast": "CIV", "czech republic": "CZE", "drc": "COD", "dr congo": "COD",
           "congo-kinshasa": "COD", "congo-brazzaville": "COG", "turkey": "TUR", "holland": "NLD", "uae": "ARE",
           "east timor": "TLS", "cape verde": "CPV", "swaziland": "SWZ", "macedonia": "MKD", "bangla desh": "BGD"}

#: larger regions for the glass stack: name -> (centre latitude, centre longitude, cap radius in degrees, hours ahead of UTC, clock name)
REGIONS = {
    "India and Bangladesh": (21.0, 87.0, 21.0, 5.5, "IST"),
    "South Asia": (22.0, 80.0, 24.0, 5.5, "IST"),
    "Southeast Asia": (8.0, 112.0, 26.0, 7.0, "UTC+7"),
    "East Asia": (36.0, 118.0, 24.0, 8.0, "UTC+8"),
    "Middle East": (28.0, 46.0, 22.0, 3.0, "UTC+3"),
    "Europe": (52.0, 12.0, 24.0, 1.0, "CET"),
    "North Atlantic": (48.0, -32.0, 30.0, 0.0, "UTC"),
    "East Africa": (0.0, 38.0, 20.0, 3.0, "EAT"),
    "West Africa": (11.0, 2.0, 22.0, 0.0, "UTC"),
    "Southern Africa": (-24.0, 25.0, 20.0, 2.0, "SAST"),
    "North America": (42.0, -98.0, 30.0, -6.0, "CST"),
    "Central America and the Caribbean": (17.0, -80.0, 22.0, -5.0, "UTC−5"),
    "South America": (-18.0, -60.0, 34.0, -3.0, "UTC−3"),
    "Australia": (-26.0, 134.0, 24.0, 9.5, "ACST"),
    "South-west Pacific": (-20.0, 172.0, 26.0, 12.0, "UTC+12"),
    "Arctic": (88.0, 0.0, 30.0, 0.0, "UTC"),
}


def plain(text: str) -> str:
    """Lower case, no accents, single spaces ("Côte d'Ivoire" -> "cote d'ivoire")."""
    t = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return " ".join(t.lower().replace(",", " ").split())


@lru_cache(maxsize=1)
def countries() -> list[dict]:
    """Every country, A to Z: dict(iso, name, bbox (west, south, east, north of the main part), lat0, lon0, rad_deg,
    capital, tz (IANA name of the capital's zone, "" if unknown))."""
    return json.loads(_data.path(GROUP, "countries.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _by_key() -> dict:
    out = {}
    for c in countries():
        out[c["iso"].lower()] = c
        out[plain(c["name"])] = c
    for a, iso in ALIASES.items():
        if iso.lower() in out:
            out[a] = out[iso.lower()]
    return out


def country(text: str) -> dict:
    """One country from "Bangladesh", "bangladesh" or "BGD". ValueError with suggestions when nothing matches."""
    t = plain(text)
    K = _by_key()
    if t in K:
        return K[t]
    close = [c["name"] for c in countries() if t and (t in plain(c["name"]) or plain(c["name"]).startswith(t[:4]))]
    if len(close) == 1:
        return K[plain(close[0])]
    raise ValueError(f"no country {text!r} in the list" + (f"; did you mean: {', '.join(close[:8])}?" if close else
                     ' (use the English name, e.g. "Bangladesh", or the three-letter code, e.g. "BGD")'))


def country_names() -> list[str]:
    return [c["name"] for c in countries()]


@lru_cache(maxsize=1)
def places() -> list[dict]:
    """Every listed city and town: dict(name, iso, lat, lon, pop), largest first."""
    raw = json.loads(gzip.decompress(_data.path(GROUP, "places.json.gz").read_bytes()).decode("utf-8"))
    return [dict(name=r[0], iso=r[1], lat=r[2], lon=r[3], pop=r[4]) for r in raw]


def cities(country_name: str, limit: int | None = None) -> list[dict]:
    """The cities and towns of one country, largest first."""
    iso = country(country_name)["iso"]
    out = [p for p in places() if p["iso"] == iso]
    return out[:limit] if limit else out


def city(name: str, country_name: str | None = None) -> dict:
    """One listed city by name (and country, if several countries have a city of that name)."""
    t = plain(name)
    hits = [p for p in (cities(country_name) if country_name else places()) if plain(p["name"]) == t]
    if not hits:
        raise ValueError(f"no city {name!r} in the list" + (f" of {country_name}" if country_name else ""))
    return hits[0]


def km(lat0, lon0, lat, lon):
    """Great-circle distance in km from one point to one or many."""
    la0, la, dlo = np.deg2rad(lat0), np.deg2rad(lat), np.deg2rad(np.asarray(lon, float) - lon0)
    a = np.sin((la - la0) / 2) ** 2 + np.cos(la0) * np.cos(la) * np.sin(dlo / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def nearest_city(lat: float, lon: float) -> tuple[dict, float]:
    """The listed city nearest to a point, and its distance in km."""
    P = places()
    d = km(lat, lon, np.array([p["lat"] for p in P]), np.array([p["lon"] for p in P]))
    i = int(np.argmin(d))
    return P[i], float(d[i])


def country_at(lat: float, lon: float) -> dict | None:
    """The country whose main-part box holds the point and whose listed city is nearest (a quick guess, good enough to
    choose a list; ``None`` over the open sea)."""
    p, d = nearest_city(lat, lon)
    if d > 600:
        return None
    return _by_key().get(p["iso"].lower())


def regions() -> dict:
    """Named regions as caps: name -> dict(lat0, lon0, rad_deg, local=(hours ahead of UTC, clock name))."""
    return {k: dict(lat0=v[0], lon0=v[1], rad_deg=v[2], local=(v[3], v[4])) for k, v in REGIONS.items()}


def utc_offset(tz: str, when=None) -> tuple[float, str] | None:
    """Hours ahead of UTC of an IANA zone at ``when`` (a datetime in UTC; default now) and a label such as "UTC+6".
    ``None`` when the zone is unknown or no time-zone data are installed."""
    import datetime as dt

    if not tz:
        return None
    try:
        from zoneinfo import ZoneInfo

        when = (when or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)).replace(tzinfo=dt.timezone.utc)
        off = when.astimezone(ZoneInfo(tz)).utcoffset().total_seconds() / 3600.0
    except Exception:  # noqa: BLE001  (no tzdata on this machine, or an unknown zone name)
        return None
    h = int(abs(off))
    m = int(round((abs(off) - h) * 60))
    return off, f"UTC{'+' if off >= 0 else '−'}{h}" + (f":{m:02d}" if m else "")
