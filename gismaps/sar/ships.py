"""gismaps.sar.ships: ships at sea, found as bright dots on a dark sea in one Sentinel-1 picture.

    from gismaps.sar import ships
    made = ships.make(preset="singapore", outputs=("poster", "gif", "video", "page"))
    made = ships.make(lat=22.17, lon=91.70, radius_km=22, date=("2025-01-01", "2025-01-31"))

    python -m gismaps.sar ships --preset singapore --outputs poster,gif,video

Calm sea reflects the radar pulse away like a mirror and stays dark; the steel walls and decks of a ship throw it
straight back and shine. A *CFAR* detector (constant false alarm rate, ``gismaps.sar.radar.cfar``) walks over the
sea and marks every cell that is far brighter than the sea around it. With ``passes=3`` or more the same is done
on several dates: what shines at the same spot on most dates is not a moving ship but something fixed (a platform,
a beacon, a wreck, or a ship long at anchor).

What it cannot tell: what kind of ship, or whose. Small wooden and fibreglass boats return little and are missed;
rough sea, rain cells and the bright "ghost" echoes of large ships give false marks. Lengths are rough: a 20 to
40 m cell and the smear of a bright target make every ship look longer and wider than it is.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .. import credit
from . import floods as FL
from . import places as PL
from . import radar
from . import s1
from . import sheet as SH

OUTPUTS = FL.OUTPUTS
CHARTS = ("sizes", "dates")

PRESETS = {
    "singapore": dict(label="Singapore Strait: the waiting room", lat=1.205, lon=103.86, radius_km=24, date=("2025-03-01", "2025-03-31"), theme="night_satellite", chart="sizes",
                      country="Singapore", title="Ships at anchor and under way off Singapore",
                      story="South of Singapore the lane between the Indian Ocean and the South China Sea narrows to a few kilometres. Ships "
                            "wait at anchor in rows on both sides of the lane for a berth, for fuel or for orders; the lane itself stays clear."),
    "chattogram": dict(label="Chattogram outer anchorage", lat=22.17, lon=91.68, radius_km=22, date=("2025-01-05", "2025-01-31"), theme="ocean_deep", chart="sizes",
                       country="Bangladesh", title="The outer anchorage of Chattogram",
                       story="The port of Chattogram lies up the shallow Karnaphuli river, and large ships cannot reach it loaded. They anchor in "
                             "the open Bay of Bengal off the river mouth and pass their cargo to smaller vessels: the bright dots are those ships."),
    "suez": dict(label="Gulf of Suez: waiting for the canal", lat=29.80, lon=32.56, radius_km=22, date=("2025-05-01", "2025-05-31"), theme="paper_atlas", chart="sizes",
                 country="Egypt", title="Suez Bay: the queue at the southern door of the canal",
                 story="Ships bound north through the Suez Canal gather in Suez Bay and enter in convoys. On a radar picture the anchored "
                       "ships dot the bay, and the canal's southern entrance shows as the gap they wait for."),
}


def sea_mask(g: dict, cache=None, log=print, shore_m: float = 250.0) -> np.ndarray:
    """True for open-sea cells: where the Copernicus DEM is at sea level (the ocean is flattened to 0 m in it), drawn
    back from the shore by ``shore_m`` so that piers, breakwaters and surf do not count as ships."""
    from scipy import ndimage as ndi

    dem = s1.elevation(g, cache, log)
    water = np.nan_to_num(dem, nan=0.0) <= 0.01
    lab, n = ndi.label(water)
    if n:
        size = np.bincount(lab.ravel())
        size[0] = 0
        water = lab == int(np.argmax(size)) if size.max() > 0.02 * water.size else water       # the sea itself, not ponds at 0 m inland
    k = max(1, int(round(shore_m / g["cell_m"])))
    return ndi.binary_erosion(water, iterations=k, border_value=1)


def detect(db, sea, g: dict, k: float = 5.0, min_cells: int = 2, max_m: float = 600.0) -> list[dict]:
    """CFAR on one picture: the targets as [dict(lat, lon, cells, length_m, contrast_db)], brightest first."""
    guard = max(3, int(round(250.0 / g["cell_m"])))
    back = max(guard + 6, int(round(1200.0 / g["cell_m"])))
    r = radar.cfar(db, sea, guard=guard, background=back, k=k, min_cells=min_cells, max_cells=int((max_m / g["cell_m"]) ** 2 / 3))
    out = []
    for row, col, n, ext, pk, con in zip(r["row"], r["col"], r["cells"], r["extent"], r["peak_db"], r["contrast_db"]):
        out.append(dict(lat=float(np.interp(row, np.arange(len(g["lat"])), g["lat"])), lon=float(np.interp(col, np.arange(len(g["lon"])), g["lon"])), cells=int(n),
                        length_m=float(g["cell_m"] * ext), contrast_db=float(con), peak_db=float(pk), row=float(row), col=float(col)))
    out.sort(key=lambda t: -t["contrast_db"])
    return out


def make(preset=None, country=None, region=None, lat=None, lon=None, radius_km=None, box=None, date=None, passes: int = 1, k: float = 5.0, polarisation: str = "VH",
         route: str = "auto", project=None, theme=None, background=None, palette=None, chart=None, icon="ship", boundaries="country", orientation: str = "landscape",
         title=None, outputs=("poster",), fast: bool = True, out_dir="out", name=None, author=credit.AUTHOR, data: str = "recorded", cache=None, log=print) -> dict:
    """Ships in a Sentinel-1 picture of a piece of sea.

    Parameters
    ----------
    lat, lon, radius_km / box : where (a strait, an anchorage, a port approach; up to about 60 km across)
    date : a date "YYYY-MM-DD" (the pass nearest before it) or (first, last): the last pass in the window that covers the map
    passes : 1 = that picture alone; 2 to 6 = also the passes before it on the same track, to tell what stays in place
    k : how many spreads brighter than the sea around it a cell must be (5 = cautious; 3.5 finds more and errs more)
    polarisation : "VH" (default: the sea is darkest, ships stand out) or "VV"
    chart : "sizes" (how long the targets are) or "dates" (how many on each pass; needs ``passes`` > 1)
    icon : the mark of the count ("ship")
    route, project, theme, background, palette, boundaries, orientation, title, outputs, fast, author : as the other explorers
    data : with a preset, "recorded" (its own date, for exact reproduction) or "latest" (the newest picture of the
        last 40 days, found when you run it). Without a preset and without ``date`` the newest picture is always used.

    Returns a dict with the paths made, ``numbers`` (count, list of targets), ``command``, ``credits``, ``record``."""
    import datetime as dt

    from ..look import icons as IC
    from ..look import mapkit as MK
    from ..look import themes as T

    given = dict(country=country, region=region, lat=lat, lon=lon, radius_km=radius_km, box=box, date=date, theme=theme, chart=chart, title=title)
    story, P = "", {}
    if data not in ("recorded", "latest"):
        raise ValueError(f'data must be "recorded" or "latest" (got {data!r})')
    if preset:
        if preset not in PRESETS:
            raise ValueError(f"no preset named {preset!r}; the presets are {', '.join(PRESETS)}")
        P = PRESETS[preset]
        story = P.get("story", "")
        if data == "latest" and date is None:
            today = dt.date.today()
            given["date"] = ((today - dt.timedelta(days=40)).isoformat(), today.isoformat())
            log(f"latest data: the newest picture between {given['date'][0]} and {given['date'][1]}")
        placed = any(given[q] is not None for q in ("region", "lat", "lon", "box"))
        for q in given:
            if given[q] is None and q in P and not (placed and q in ("lat", "lon", "radius_km", "title")) and q != "country":
                given[q] = P[q]
    country, region, lat, lon, radius_km, box, date, theme, chart, title = (given[q] for q in given)
    chart = (chart or "sizes").lower()
    if chart not in CHARTS:
        raise ValueError(f"chart must be one of {', '.join(CHARTS)} (got {chart!r})")
    if not 1 <= int(passes) <= 6:
        raise ValueError("passes must be between 1 and 6")
    if chart == "dates" and int(passes) < 2:
        raise ValueError("chart=\"dates\" compares several passes: give passes=2 or more")
    if not 2.5 <= float(k) <= 12:
        raise ValueError("k must be between 2.5 and 12")
    if icon not in IC.names():
        raise ValueError(f"no icon named {icon!r}; the icons are {', '.join(IC.names())}")
    if orientation not in ("landscape", "portrait"):
        raise ValueError(f"orientation must be landscape or portrait (got {orientation!r})")
    pol = polarisation.upper()
    if pol not in ("VV", "VH"):
        raise ValueError("polarisation must be \"VH\" or \"VV\"")
    outputs = FL.parse_outputs(outputs)
    th = T.get(theme, background=background, palette=palette)
    lay = MK.LAYOUTS[orientation]
    if lat is not None and radius_km is None:
        radius_km = 20
    where = PL.locate(None if lat is not None or box is not None else country, region, lat, lon, radius_km, box, aspect=lay["map"][2] / lay["map"][3], cache=cache)
    if preset and P.get("country") and not where.get("country"):
        where["country"] = P["country"]
    w_, s_, e_, n_ = where["box"]
    if max((e_ - w_) * s1.km_lon((s_ + n_) / 2), (n_ - s_) * s1.KM_LAT) > 140:
        raise ValueError("the map is wider than 140 km: ships are a few cells large; choose a smaller piece of sea (a point and a radius of 10 to 40 km)")
    if date is None:
        today = dt.date.today()
        date = ((today - dt.timedelta(days=40)).isoformat(), today.isoformat())
    if isinstance(date, str) and ":" not in date and "/" not in date:
        d1 = dt.date.fromisoformat(date[:10])
        date = ((d1 - dt.timedelta(days=13)).isoformat(), d1.isoformat())
    win = FL.parse_window(date, "date")
    use = FL.pick_route(route, project, log)
    src = s1 if use == "stac" else __import__("gismaps.sar.gee", fromlist=["x"])
    g = s1.grid(where["box"], 3.2e6 if fast else 8e6)                      # (ships are a few cells large: the finest grid the size allows, 20 to 40 m)
    g = s1.grid(where["box"], cell_m=max(20.0, min(g["cell_m"], 40.0)))
    log(f"place: {where['label']}; grid {g['shape'][1]} x {g['shape'][0]} cells of {g['cell_m']:g} m")
    back = (dt.date.fromisoformat(win[0]) - dt.timedelta(days=14 * int(passes))).isoformat() if int(passes) > 1 else win[0]
    ps = [p for p in src.passes(src.search(g["box"], back, win[1], log=log), g["box"]) if pol in p["pols"]]
    inwin = [p for p in ps if p["date"] >= win[0] and p["cover"] >= 0.9] or [p for p in ps if p["date"] >= win[0]]
    if not inwin:
        raise ValueError(f"no Sentinel-1 picture with {pol} here between {win[0]} and {win[1]}: widen the dates")
    main = max(inwin, key=lambda p: (round(p["cover"], 1), p["time"]))
    same = [p for p in ps if p["track"] == main["track"] and p["time"] <= main["time"]][-int(passes):]
    sea = sea_mask(g, cache, log)
    if sea.mean() < 0.03:
        raise ValueError("there is almost no open sea in this map: move the point out to sea")
    runs = []
    for p in same:
        lin = src.read_pass(p, g, pol, cache=cache, log=log)
        db = radar.to_db(lin)
        runs.append(dict(date=p["date"], time=p["time"], platform=p["platform"], db=db, targets=detect(db, sea, g, float(k))))
        log(f"  {p['date']}: {len(runs[-1]['targets'])} bright targets")
    top = runs[-1]
    tg = top["targets"]
    r_same = max(2.0, 120.0 / g["cell_m"])
    for t in tg:                                                    # on how many of the other dates is something at the same spot?
        t["also_on"] = sum(any(abs(o["row"] - t["row"]) <= r_same and abs(o["col"] - t["col"]) <= r_same for o in r["targets"]) for r in runs[:-1])
        t["fixed"] = len(runs) >= 3 and t["also_on"] >= len(runs) - 1
    n_fixed = sum(t["fixed"] for t in tg)
    lens = np.array([t["length_m"] for t in tg]) if tg else np.zeros(0)
    area = lambda m: float((m.sum(1) * (g["dy"] * s1.KM_LAT) * (g["dx"] * 111.320 * np.cos(np.radians(g["lat"])))).sum())  # noqa: E731
    nums = dict(date=top["date"], time_utc=top["time"][11:16], satellite=top["platform"], track=main["track"], orbit=main["orbit"], polarisation=pol, k=float(k), cell_m=g["cell_m"],
                targets=len(tg), fixed=n_fixed, moving_or_new=len(tg) - n_fixed, sea_km2=round(area(sea), 1), per_100_km2=round(100 * len(tg) / max(area(sea), 1e-9), 1),
                longer_than_150_m=int((lens >= 150).sum()), by_date=[dict(date=r["date"], targets=len(r["targets"])) for r in runs],
                list=[dict(lat=round(t["lat"], 5), lon=round(t["lon"], 5), length_m=round(t["length_m"]), contrast_db=round(t["contrast_db"], 1), also_on=t["also_on"]) for t in tg[:400]])
    place = where.get("country") or where["label"]
    title = title or f"Ships off {place} on {FL.nice_date(top['date'])}"
    sub = (f"Bright targets on the sea in the Sentinel-1 radar picture of {FL.nice_date(top['date'])}, {top['time'][11:16]} UTC ({pol}, cells of {g['cell_m']:g} m): "
           f"cells at least {k:g} spreads brighter than the sea around them. Small boats are missed; lengths are rough.")
    kicker = f"Ships from radar · {FL.nice_date(top['date'])}"
    c = SH.colours(th)
    lo, hi = (-31.0, -12.0) if pol == "VH" else (-25.0, -5.0)
    land_col = T.rgb(T.mix(th.land, th.ink, 0.16) if th.mood == "dark" else T.mix(th.land, th.ink, 0.10))
    years = sorted({r["date"][:4] for r in runs})
    creds = ["Contains modified Copernicus Sentinel data " + "–".join(sorted({years[0], years[-1]})) + (" (processed in Google Earth Engine)" if use == "gee" else " (RTC: Microsoft Planetary Computer)"),
             "Sea mask: Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA"]
    ship_col, fixed_col = (th.accent, th.colour(0))

    def picture(db=None) -> np.ndarray:
        rgb = SH.radar_rgb(top["db"] if db is None else db, th, lo, hi)
        land = ~sea
        rgb[land] = 0.22 * rgb[land] + 0.78 * land_col
        return rgb

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = name or f"sar_ships_{preset or FL.slug(where['label'])}"
    geo = [None]
    # the densest 6 km window, for the close-up
    zr = max(20, int(round(3000.0 / g["cell_m"])))
    if tg:
        H = np.zeros(g["shape"], "float32")
        for t in tg:
            H[int(t["row"]), int(t["col"])] += 1
        from scipy.ndimage import uniform_filter

        zy, zx = np.unravel_index(int(np.argmax(uniform_filter(H, 2 * zr + 1, mode="constant"))), H.shape)
    else:
        zy, zx = g["shape"][0] // 2, g["shape"][1] // 2
    zy, zx = int(np.clip(zy, zr, g["shape"][0] - zr - 1)), int(np.clip(zx, int(zr * 1.6), g["shape"][1] - int(zr * 1.6) - 1))
    zsl = (slice(zy - zr, zy + zr), slice(zx - int(zr * 1.6), zx + int(zr * 1.6)))

    def panels(s):
        def draw(fr):
            x, y, w, h = s.panels["key"]
            IC.draw(fr.ax, icon, x + 17, y + 20, 30, colour=ship_col, zorder=20)
            fr.text(x + 48, y + 28, "Bright target on the sea (a ship, most often)", 18)
            if len(runs) >= 3:
                fr.ax.scatter([x + 17], [y + 56], s=120, marker="s", facecolors="none", edgecolors=fixed_col, linewidths=2.0, zorder=20)
                fr.text(x + 48, y + 62, f"At the same spot on the {len(runs) - 1} earlier passes too", 18)
            fr.key(x, y + (96 if len(runs) >= 3 else 64), [("box", tuple(land_col), "Land and the shore strip (not searched)")], size=18)
            z = picture()[zsl]
            z2 = z.copy()
            s.thumbs(fr, [z, z2], [f"Close-up, {2 * zr * 1.6 * g['cell_m'] / 1000:.0f} km wide", "The same with the marks"], heading="WHERE THE TARGETS ARE DENSEST")
            tx, ty, tw, thh = s.panels["thumbs"]
            ty, thh = ty + 28, thh - 28
            pw = (tw - 14) / 2
            ph = min(thh - 28, pw * z.shape[0] / z.shape[1])
            for t in tg:
                if zsl[0].start <= t["row"] < zsl[0].stop and zsl[1].start <= t["col"] < zsl[1].stop:
                    px = tx + pw + 14 + (t["col"] - zsl[1].start) / z.shape[1] * pw
                    py = ty + (t["row"] - zsl[0].start) / z.shape[0] * ph
                    fr.ax.scatter([px], [py], s=70, marker="s" if t["fixed"] else "o", facecolors="none", edgecolors=fixed_col if t["fixed"] else ship_col, linewidths=1.5, zorder=21)
            fr.ax.set_xlim(0, fr.W)
            fr.ax.set_ylim(fr.H, 0)
        return draw

    def moving(s, fr, t: float = 1.0, caption=None):
        x0, y0, mw, mh = s.rect
        cut = x0 + t * mw
        shown = 0
        hide = getattr(s, "_keep_out", None)
        if hide is None:
            S = 190 if s.orientation == "landscape" else 170
            hide = s._keep_out = (x0 + mw - S - 22, y0 + mh - S - 22) if s.locator else (1e9, 1e9)
        if tg:
            PX, PY = s.xy(np.array([q["lon"] for q in tg]), np.array([q["lat"] for q in tg]))
            fixed = np.array([q["fixed"] for q in tg], bool)
            passed = PX <= cut
            shown = int(passed.sum())
            # (targets at the very edge or under the locator map are counted, not ringed)
            ring = passed & (PX > x0 + 8) & (PX < x0 + mw - 8) & (PY > y0 + 8) & (PY < y0 + mh - 8) & ~((PX > hide[0]) & (PY > hide[1]))
            near = np.clip(1 - (cut - PX) / (0.06 * mw), 0, 1) if t < 1 else np.zeros(len(tg))
            for sel, marker, colr in ((ring & ~fixed, "o", ship_col), (ring & fixed, "s", fixed_col)):
                if sel.any():
                    fr.ax.scatter(PX[sel], PY[sel], s=110 * (1 + 1.6 * near[sel]), marker=marker, facecolors="none", edgecolors=colr, linewidths=1.6 + near[sel], zorder=14, alpha=0.95)
        if t < 1:
            fr.ax.plot([cut, cut], [y0, y0 + mh], color=th.accent, lw=2.0, alpha=0.9, zorder=16)
        zx0, zy0 = s.xy(g["lon"][zsl[1].start], g["lat"][zsl[0].start])
        zx1, zy1 = s.xy(g["lon"][zsl[1].stop - 1], g["lat"][zsl[0].stop - 1])
        fr.ax.plot([zx0, zx1, zx1, zx0, zx0], [zy0, zy0, zy1, zy1, zy0], color=th.ink, lw=1.0, ls=(0, (4, 3)), zorder=13)
        x, y, w, h = s.panels["big"]
        IC.draw(fr.ax, icon, x + 44, y + 52, 84, colour=ship_col, zorder=20)
        fr.fit_text(x + 104, y + 88, f"{shown:,}", 104, w - 110, role="num", colour=ship_col)
        fr.text(x + 2, y + 124, f"bright targets on {nums['sea_km2']:,.0f} km² of sea" + (f" ({nums['per_100_km2']:g} per 100 km²)" if t >= 1 else ""), 21, colour=th.muted)
        fr.text(x + 2, y + 150, (f"{n_fixed} of them at the same spot on {len(runs) - 1} earlier passes" if len(runs) >= 3 else f"{nums['longer_than_150_m']} of them look longer than 150 m") if t >= 1 else "",
                21, colour=th.muted)
        rect = s.panels["chart"]
        if chart == "dates":
            SH.bars(fr, rect, [(FL.nice_date(r["date"]), len(r["targets"]), "") for r in runs], t, title="BRIGHT TARGETS ON EACH PASS", colour=ship_col, unit="", fmt=lambda v: f"{v:,.0f}")
        else:
            edges = [0, 75, 125, 175, 250, 350, 1e9]
            labs = ["under 75 m", "75 to 125 m", "125 to 175 m", "175 to 250 m", "250 to 350 m", "over 350 m"]
            px_ = [s.xy(q["lon"], q["lat"])[0] <= cut for q in tg]
            cnt = [int(sum(1 for q, ok in zip(tg, px_) if ok and a <= q["length_m"] < b)) for a, b in zip(edges[:-1], edges[1:])]
            SH.bars(fr, rect, [(la, v, "") for la, v in zip(labs, cnt)], 1.0, title="HOW LONG THEY LOOK (rough: the radar smears a bright ship)", colour=ship_col, unit="", fmt=lambda v: f"{v:,.0f}", most=6)
        if caption:
            FL.chip(s, fr, caption)

    def sheet_at(scale):
        s = SH.Sheet(where, g, th, orientation, scale, title, sub, kicker, creds, author, boundaries, None, cache=cache, log=log, geo=geo[0])
        geo[0] = s.geo
        for q in tg:                                   # (sea and place names keep clear of the rings)
            px, py = s.xy(q["lon"], q["lat"])
            s.keep_out.append((float(px) - 9, float(py) - 9, float(px) + 9, float(py) + 9))
        s.static(panels(s))
        return s

    res = dict(numbers=nums, where={q: v for q, v in where.items() if q != "shape"}, data=dict(grid=g, runs=runs, sea=sea))
    sh = None
    if "poster" in outputs:
        sh = sheet_at(1.0 if fast else 2.0)
        fr = sh.frame_on(sh.compose(picture()))
        moving(sh, fr, 1.0)
        res["poster"] = fr.save(out_dir / f"{stem}.png")
        log(f"poster: {res['poster']}")
    if "video" in outputs or "gif" in outputs:
        quick = fast or "video" not in outputs          # (a GIF alone is made from the quick film: it is 640 pixels wide anyway)
        sf = 0.5 if quick else 1.0
        if sh is None or sh.scale != sf:
            sh = sheet_at(sf)
        fps = 15 if quick else 30
        mp4 = out_dir / f"{stem}.mp4"
        page = sh.compose(picture())
        film = MK.Film(mp4, page.shape[1::-1], fps=fps, crf=22 if quick else 19)

        def emit(pg, t, cap, repeat=1):
            fr = sh.frame_on(pg)
            moving(sh, fr, t, cap)
            film.add(fr.image(), repeat)
            fr.close()

        for r in runs[:-1][-3:]:
            emit(sh.compose(picture(r["db"])), 0.0, f"EARLIER PASS · {FL.nice_date(r['date'])}", int(1.0 * fps))
        emit(page, 0.0, f"THE RADAR PICTURE · {FL.nice_date(top['date'])}", int(1.6 * fps))
        n = int(8.0 * fps)
        for i in range(n):
            emit(page, (i + 1) / (n + 1), "LOOKING FOR CELLS FAR BRIGHTER THAN THE SEA ROUND THEM")
        emit(page, 1.0, f"{len(tg):,} BRIGHT TARGETS · {FL.nice_date(top['date'])}", int(3.5 * fps))
        film.close()
        log(f"film: {mp4} ({film.seconds:.1f} s)")
        if "gif" in outputs:
            res["gif"] = MK.gif_from(mp4, out_dir / f"{stem}.gif", max_mb=5.0, width=640, fps=8)
        if "video" in outputs:
            res["video"] = mp4
        else:
            mp4.unlink()
    if sh is None:
        sh = sheet_at(0.5)
    creds = sh.credits_
    if "page" in outputs:
        from . import web

        grey = np.repeat(np.clip((np.nan_to_num(top["db"], nan=lo) - lo) / (hi - lo), 0, 1)[..., None], 3, -1)
        L = [web.layer(f"Radar picture ({top['date']})", grey, np.isfinite(top["db"]), g["box"])]
        res["page"] = web.write(out_dir / f"{stem}.html", title, sub, g["box"], L, th, big=f"{len(tg):,} bright targets", big_sub=f"on {nums['sea_km2']:,.0f} km² of sea; tap a ring for its numbers",
                                rows=[(i + 1, f"{t['lat']:.4f}, {t['lon']:.4f}", f"{t['length_m']:.0f}", f"{t['contrast_db']:.0f}") for i, t in enumerate(tg[:60])],
                                head=("#", "Latitude, longitude", "Looks about, m", "Brighter than the sea, dB"), credits=creds, author=author, story=story,
                                fallback=Path(res["poster"]).name if "poster" in res else None,
                                points=[dict(lat=t["lat"], lon=t["lon"], text=f"about {t['length_m']:.0f} m; {t['contrast_db']:.0f} dB brighter than the sea" + ("; also there on earlier passes" if t["fixed"] else "")) for t in tg[:600]])
    params = dict(preset=preset, country=country, region=region, lat=lat, lon=lon, radius_km=where.get("radius_km"), box=[round(float(v), 4) for v in box] if box is not None else None,
                  date=list(win), passes=int(passes), k=float(k), polarisation=pol, route=route, theme=th.name, background=background, palette=palette, chart=chart, icon=icon,
                  boundaries=boundaries, orientation=orientation, outputs=list(outputs), fast=bool(fast), author=author, name=name, data=data)
    cmd = ["python -m gismaps.sar ships"]
    if preset:
        cmd.append(f"--preset {preset}")
        recorded = tuple(FL.parse_window(P["date"], "date")) if P.get("date") else None
        if tuple(win) != recorded:                       # (another window than the preset's own, e.g. the newest data: say it)
            cmd.append(f"--date {win[0]}:{win[1]}")
    else:
        cmd.append((f"--lat {lat:g} --lon {lon:g} --radius-km {where['radius_km']:g}" if lat is not None else "--box " + ",".join(f"{v:g}" for v in box)) + f" --date {win[0]}:{win[1]}")
    if int(passes) != 1:
        cmd.append(f"--passes {int(passes)}")
    if float(k) != 5.0:
        cmd.append(f"--k {k:g}")
    if pol != "VH":
        cmd.append(f"--polarisation {pol}")
    if th.name != P.get("theme", "classic_dark"):
        cmd.append(f"--theme {th.name}")
    if chart != P.get("chart", "sizes"):
        cmd.append(f"--chart {chart}")
    cmd.append("--outputs " + ",".join(outputs))
    if not fast:
        cmd.append("--full")
    if author is None:
        cmd.append("--no-author")
    elif author != credit.AUTHOR:
        cmd.append(f'--author "{author}"')
    if name:
        cmd.append(f"--name {name}")
    res["command"] = " ".join(cmd)
    res["credits"] = creds
    record = dict(explorer="sar_ships", title=title, subtitle=sub, story=story, command=res["command"], parameters=params,
                  data_version=dict(mode=data, run_date=dt.date.today().isoformat(), radar_picture=f"{top['date']} {top['time']} UTC", window=list(win)),
                  place=dict(label=where["label"], kind=where["kind"], box=[round(v, 5) for v in where["box"]], centre=[round(v, 5) for v in where["centre"]], countries=where.get("isos", [])),
                  data=dict(radar="Sentinel-1 IW GRD, " + ("Earth Engine COPERNICUS/S1_GRD" if use == "gee" else "RTC gamma nought, Planetary Computer sentinel-1-rtc"), route=use,
                            passes=[dict(date=r["date"], time=r["time"], satellite=r["platform"]) for r in runs], sea_mask="Copernicus DEM GLO-30, cells at 0 m, drawn back 250 m from the shore"),
                  method=[f"Sea mask from the height model; CFAR on {pol} in decibels: a cell is a detection when it is more than {k:g} spreads brighter than the mean of the sea in a ring round it "
                          f"(guard {max(3, int(round(250.0 / g['cell_m'])))} cells, ring to {max(9, int(round(1200.0 / g['cell_m'])))} cells).",
                          "Touching detections are one target; single cells and targets larger than about 600 m are dropped.",
                          "Length = the longest span of the target's cells times the cell size; rough (the smear of a bright target adds to it)."],
                  numbers=nums, credits=creds, author=credit.author_line(author), files={q: Path(res[q]).name for q in ("poster", "gif", "video", "page") if q in res})
    res["json"] = out_dir / f"{stem}.json"
    res["json"].write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    res["record"] = record
    return res


def code(**choices) -> str:
    keep = {q: v for q, v in choices.items() if v not in (None, "", False) or q == "author"}
    rows = [f"    {q}={v!r}," for q, v in keep.items()]
    return "from gismaps.sar import ships\n\nmade = ships.make(\n" + "\n".join(rows) + "\n)\nprint(made[\"command\"])"
