"""gismaps.themes.placenames: the adapter between the themes and the shared place-name module.

The themes ask two questions: "where is this point, in words?" (``now_over``) and "which names belong near this
point on the picture?" (``proximity_labels``). When the shared module ``gismaps.placenames`` is installed its answers
are used unchanged. Without it the answers come from Natural Earth alone (country and nearest large town), so the
themes never depend on it.
"""
from __future__ import annotations

import numpy as np

try:                                                     # the shared module, when the repository has it
    from .. import placenames as _shared
except Exception:  # noqa: BLE001  (not there, or its own inputs are missing)
    _shared = None


def km(lat0, lon0, lat1, lon1):
    """Great-circle distance in km (arrays allowed)."""
    r = np.pi / 180
    a = np.sin((np.asarray(lat1) - lat0) * r / 2) ** 2 + np.cos(lat0 * r) * np.cos(np.asarray(lat1) * r) * np.sin((np.asarray(lon1) - lon0) * r / 2) ** 2
    return 12742.0 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def compass(lat0: float, lon0: float, lat: float, lon: float) -> str:
    """Where (lat, lon) lies from (lat0, lon0): north, north-east ..."""
    r = np.pi / 180
    dl = (lon - lon0) * r
    b = np.degrees(np.arctan2(np.sin(dl) * np.cos(lat * r), np.cos(lat0 * r) * np.sin(lat * r) - np.sin(lat0 * r) * np.cos(lat * r) * np.cos(dl))) % 360
    return ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"][int((b + 22.5) // 45) % 8]


def _fallback_now_over(lat: float, lon: float) -> dict:
    from .. import boundaries as B
    from . import core as K

    lon = ((lon + 180) % 360) - 180
    rows = K._places()[:1200]
    d = km(lat, lon, np.array([r[1] for r in rows]), np.array([r[2] for r in rows]))
    j = int(np.argmin(d))
    city, dist = rows[j][0], float(d[j])
    where = f"near {city}" if dist < 15 else f"{round(dist / 10) * 10 if dist >= 100 else round(dist):.0f} km {compass(rows[j][1], rows[j][2], lat, lon)} of {city}"
    hit = B.country_at(lat, lon)
    inside = False
    if hit:
        import shapely

        g = next(c["geom"] for c in K.countries() if c["iso"] == hit[0])
        inside = bool(g.contains(shapely.Point(lon, lat)))
    res = dict(land=inside, country=hit[1] if inside else "", iso=hit[0] if inside else "", admin1="", admin2="", sea="", city=city,
               km=round(dist), direction=compass(rows[j][1], rows[j][2], lat, lon))
    res["lines"] = [hit[1], where] if inside else ["Over the sea", where]
    res["text"] = " · ".join(res["lines"])
    return res


def now_over(lat: float, lon: float, cache=None) -> dict:
    """Where a point is, in words: dict(text, lines, land, country, iso, ..., city, km, direction)."""
    if _shared is not None:
        try:
            return _shared.now_over(lat, lon, cache)
        except Exception:  # noqa: BLE001  (its gazetteer could not be read: answer from Natural Earth)
            pass
    return _fallback_now_over(float(lat), float(lon))


def proximity_labels(eye, to_xy, size, isos=(), near_km: float = 150.0, far_km: float = 250.0, max_labels: int = 8, avoid=(), **kw) -> list[dict]:
    """Names to show round a moving point: at most ``max_labels`` of dict(name, x, y, alpha, km), nearest first.
    With the shared module these are district names; without it, the large towns of Natural Earth."""
    if _shared is not None and isos:
        try:
            return _shared.proximity_labels(eye, to_xy, size, isos, near_km, far_km, max_labels, avoid, **kw)
        except Exception:  # noqa: BLE001
            pass
    from . import core as K

    lat0, lon0 = eye
    out, boxes = [], []
    W, H = size
    for name, lat, lon, _pop in K._places():
        d = float(km(lat0, lon0, lat, lon))
        if d > far_km:
            continue
        x, y = (float(v) for v in to_xy(lon, lat))
        hw, hh = len(name) * 6.5 + 8, 15.0
        if not (hw < x < W - hw and hh < y < H - hh) or any(abs(x - bx) < hw + bw and abs(y - by) < hh + bh for bx, by, bw, bh in boxes):
            continue
        boxes.append((x, y, hw, hh))
        out.append(dict(name=name, x=x, y=y, km=round(d), alpha=float(np.clip((far_km - d) / max(far_km - near_km, 1e-6), 0, 1))))
        if len(out) >= max_labels:
            break
    return sorted(out, key=lambda o: o["km"])
