"""Make the two small files of ``gismaps.gazetteer`` from Natural Earth (public domain).

    python tools/build_gazetteer.py

``data/gazetteer/countries.json``   one row per country: ISO code, English name, the box of its main part, the round cap
                                    that holds the main part (centre, angular radius), the capital and its time zone
``data/gazetteer/places.json.gz``   the populated places (name, ISO code, lat, lon, population), largest first

"Main part": the largest piece of the country and every piece whose centre lies within 12 degrees of that piece's box,
so that the box of France is not stretched to French Guiana, or that of the United States to Hawaii.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "gazetteer"

FIX_ISO = {"France": "FRA", "Norway": "NOR", "Kosovo": "XKX", "Somaliland": "SOL", "N. Cyprus": "CYN"}
SHORT = {"United States of America": "United States", "Dem. Rep. Congo": "Democratic Republic of the Congo",
         "Central African Rep.": "Central African Republic", "Dominican Rep.": "Dominican Republic", "Eq. Guinea": "Equatorial Guinea",
         "S. Sudan": "South Sudan", "Bosnia and Herz.": "Bosnia and Herzegovina", "Solomon Is.": "Solomon Islands",
         "W. Sahara": "Western Sahara", "Czechia": "Czechia", "Côte d'Ivoire": "Côte d'Ivoire", "eSwatini": "Eswatini",
         "N. Cyprus": "Northern Cyprus", "Falkland Is.": "Falkland Islands", "Fr. S. Antarctic Lands": "French Southern Lands",
         "Marshall Is.": "Marshall Islands", "N. Mariana Is.": "Northern Mariana Islands", "St. Vin. and Gren.": "Saint Vincent and the Grenadines",
         "St. Kitts and Nevis": "Saint Kitts and Nevis", "Antigua and Barb.": "Antigua and Barbuda", "Cayman Is.": "Cayman Islands",
         "Turks and Caicos Is.": "Turks and Caicos Islands", "British Virgin Is.": "British Virgin Islands", "U.S. Virgin Is.": "United States Virgin Islands",
         "Faeroe Is.": "Faroe Islands", "Cook Is.": "Cook Islands", "Fr. Polynesia": "French Polynesia", "São Tomé and Principe": "São Tomé and Príncipe"}


def xyz(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)


def main_part(geom):
    polys = sorted(getattr(geom, "geoms", [geom]), key=lambda p: p.area, reverse=True)
    w, s, e, n = polys[0].bounds
    keep = [polys[0]]
    for p in polys[1:]:
        c = p.representative_point()
        if w - 12 <= c.x <= e + 12 and s - 12 <= c.y <= n + 12:
            keep.append(p)
    return keep


def build() -> None:
    import cartopy.io.shapereader as shp

    OUT.mkdir(parents=True, exist_ok=True)
    caps = {}
    pp = shp.Reader(shp.natural_earth(resolution="10m", category="cultural", name="populated_places"))
    places = []
    for r in pp.records():
        a = r.attributes
        iso = a.get("ADM0_A3") or ""
        iso = {"SDS": "SSD", "PSX": "PSE", "KOS": "XKX", "SAH": "ESH"}.get(iso, iso)
        name = a.get("NAME_EN") or a.get("NAME") or a.get("NAMEASCII")
        pop = int(a.get("POP_MAX") or 0)
        lat, lon = float(a["LATITUDE"]), float(a["LONGITUDE"])
        places.append([name, iso, round(lat, 3), round(lon, 3), pop])
        if a.get("ADM0CAP") == 1 and (iso not in caps or pop > caps[iso][2]):
            caps[iso] = (name, a.get("TIMEZONE") or "", pop)
    places.sort(key=lambda p: -p[4])
    (OUT / "places.json.gz").write_bytes(gzip.compress(json.dumps(places, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0))

    rows = []
    for r in shp.Reader(shp.natural_earth(resolution="50m", category="cultural", name="admin_0_countries")).records():
        a = r.attributes
        nm = a.get("NAME_EN") or a["NAME"]
        iso = a.get("ADM0_A3") or a.get("ISO_A3")
        iso = FIX_ISO.get(a["NAME"], iso)
        iso = {"SDS": "SSD", "PSX": "PSE", "KOS": "XKX", "SAH": "ESH"}.get(iso, iso)
        if iso in ("ATA",) or not iso or iso == "-99":
            continue
        nm = SHORT.get(a["NAME"], nm)
        nm = {"People's Republic of China": "China", "United States of America": "United States", "The Gambia": "Gambia",
              "The Bahamas": "Bahamas", "Republic of the Congo": "Republic of the Congo", "Federated States of Micronesia": "Micronesia",
              "Kingdom of the Netherlands": "Netherlands", "Republic of Ireland": "Ireland", "Republic of Cabo Verde": "Cabo Verde",
              "Turkey": "Türkiye"}.get(nm, nm)
        keep = main_part(r.geometry)
        pts = np.concatenate([np.asarray(p.exterior.coords)[:, :2] for p in keep])
        v = xyz(pts[:, 1], pts[:, 0])
        c = v.mean(0)
        c /= np.linalg.norm(c)
        lat0, lon0 = float(np.degrees(np.arcsin(c[2]))), float(np.degrees(np.arctan2(c[1], c[0])))
        rad = float(np.degrees(np.arccos(np.clip(v @ c, -1, 1)).max()))
        w, s, e, n = (float(f(q)) for f, q in ((np.min, pts[:, 0]), (np.min, pts[:, 1]), (np.max, pts[:, 0]), (np.max, pts[:, 1])))
        cap = caps.get(iso, ("", "", 0))
        rows.append(dict(iso=iso, name=nm, bbox=[round(w, 2), round(s, 2), round(e, 2), round(n, 2)], lat0=round(lat0, 1), lon0=round(lon0, 1),
                         rad_deg=round(float(np.clip(rad * 1.45 + 3.0, 8.0, 38.0)), 1), capital=cap[0], tz=cap[1]))
    rows.sort(key=lambda c: c["name"].replace("Å", "A").replace("Ô", "O"))
    (OUT / "countries.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0, separators=(",", ":")), encoding="utf-8", newline="\n")
    print(len(rows), "countries;", len(places), "places;", sum(1 for c in rows if c["tz"]), "with a time zone")
    for c in rows:
        if c["name"] in ("Bangladesh", "United States", "France", "Russia", "Kenya", "Fiji", "Türkiye"):
            print(c)
    isos = {c["iso"] for c in rows}
    print("places with an ISO code not in the country list:", sorted({p[1] for p in places if p[1] not in isos})[:30])


if __name__ == "__main__":
    build()
