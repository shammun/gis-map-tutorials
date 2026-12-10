"""gismaps.sar.summary: several floods of one place on one map: how often was each cell under water?

    from gismaps.sar import summary
    made = summary.make(country="Bangladesh", region="Sylhet", years="2020-2024", events="all")
    made = summary.make(preset="haor_2020_2024", outputs=("poster", "gif", "video"))

    python -m gismaps.sar summary --country Bangladesh --region Sylhet --years 2020-2024 --events all

The events come from the open databases (``gismaps.sar.catalogue``): all that touch the map in the years you give,
or the ids you list. Each event is mapped with the same steps as a single flood map (``gismaps.sar.floods``), all on
one grid; the map then shows in how many of the events each cell held new water. The film plays the events one
after another with the running total of land flooded at least once.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .. import credit
from . import catalogue as C
from . import flooding as F
from . import floods as FL
from . import places as PL
from . import s1
from . import sheet as SH

CHARTS = ("events", "districts")
OUTPUTS = FL.OUTPUTS

PRESETS = {
    "haor_2020_2024": dict(
        label="The haor basin, five monsoons", box=(90.60, 24.30, 92.30, 25.25), country="Bangladesh", theme="blueprint", chart="events",
        baseline=("02-10", "04-20"),
        events=[dict(name="July 2020", after=("2020-07-12", "2020-07-31")), dict(name="August 2021", after=("2021-08-20", "2021-09-05")),
                dict(name="May 2022", after=("2022-05-17", "2022-05-28")), dict(name="June 2022", after=("2022-06-17", "2022-06-25")),
                dict(name="July 2023", after=("2023-07-01", "2023-07-20")), dict(name="June 2024", after=("2024-06-17", "2024-07-05"))],
        title="The haor basin of Bangladesh: where the monsoon water returns",
        story="The haors of north-east Bangladesh are wide shallow basins that fill every monsoon and are farmed in the dry season. "
              "Six high-water dates of five monsoons, each against the dry season of its own year, show which land goes under "
              "almost every year and which only in a flood like June 2022."),
}


def _pick_events(where, years, events, min_level, most, cache, log) -> list[dict]:
    """The events of the map: the rows asked for, or all of the catalogue that touch the box in the years."""
    if isinstance(events, (list, tuple)) and events and isinstance(events[0], dict):
        return [dict(e) for e in events]
    if isinstance(events, (list, tuple)):
        return [C.get(i, cache=cache, log=log) for i in events]
    if str(events).lower() != "all":
        return [C.get(i.strip(), cache=cache, log=log) for i in str(events).split(",") if i.strip()]
    w, s, e, n = where["box"]
    pad = 0.6
    rows = C.events(country=(where.get("isos") or [None])[0], years=years, min_level=min_level, cache=cache, log=log)
    keep = []
    for r in rows:
        b = r.get("box")
        inside = r.get("lat") is not None and w - pad <= r["lon"] <= e + pad and s - pad <= r["lat"] <= n + pad
        touches = b is not None and not (b[2] < w or b[0] > e or b[3] < s or b[1] > n)
        if inside or touches:
            keep.append(r)
    rank = lambda r: ({"extreme": 0, "red": 0, "very large": 1, "orange": 1, "mapped by satellite": 1, "large": 2}.get(r.get("alert") or r.get("severity"), 3), -(r.get("displaced") or 0))  # noqa: E731
    keep = sorted(sorted(keep, key=rank)[: int(most)], key=lambda r: r["start"])
    return keep


def make(preset=None, country=None, region=None, lat=None, lon=None, radius_km=None, box=None, years=None, events="all", min_level: str = "green", most: int = 8,
         baseline=None, polarisation: str = "VV", method: str = "both", change_db: float = -3.0, threshold_db="auto", route: str = "auto", project=None,
         theme=None, background=None, palette=None, chart=None, icon=None, boundaries="default", orientation: str = "landscape", title=None, outputs=("poster",),
         fast: bool = True, out_dir="out", name=None, author=credit.AUTHOR, data: str = "recorded", cache=None, log=print) -> dict:
    """How often each place was flooded over several events.

    Parameters
    ----------
    country, region / lat, lon, radius_km / box : where
    years : the period in which to list events (a year, (first, last), "2020-2024")
    events : "all" (every event of the catalogue that touches the map in ``years``), a list of ids
        (["DFO:5232", "GDACS:1102847"]), or a list of dictionaries with ``name`` and ``after=(first, last)``
    min_level : "green", "orange" or "red": the smallest GDACS alert kept when ``events="all"``
    most : at most this many events (the most severe first)
    baseline : None = each event is compared with the 60 days before it; or ("MM-DD", "MM-DD") = with that part of
        its own year (for example the dry season), so that all events are measured against a like state
    palette : the colours of "flooded in 1 ... n events" (``gismaps.look.themes.PALETTES``); "theme" = the theme's
    chart : "events" (new water of each event) or "districts" (land flooded at least once, by district)
    data : with a preset, "recorded" (its own dates, for exact reproduction) or "latest" (the floods the databases list
        for the preset's place in the last five years up to today, looked up when you run it)
    other parameters : as ``gismaps.sar.floods.make``

    Returns a dict like ``floods.make``; ``numbers`` has the events, the area flooded at least once and by count."""
    from ..look import mapkit as MK
    from ..look import themes as T

    given = dict(country=country, region=region, lat=lat, lon=lon, radius_km=radius_km, box=box, theme=theme, chart=chart, title=title, baseline=baseline)
    story, P = "", {}
    if data not in ("recorded", "latest"):
        raise ValueError(f'data must be "recorded" or "latest" (got {data!r})')
    if preset and data == "latest" and events == "all" and not years:
        import datetime as _dt

        y = _dt.date.today().year
        years, min_level = (y - 4, y), (min_level if min_level != "green" else "orange")
        log(f"latest data: the floods listed for this place from {y - 4} to today ({_dt.date.today().isoformat()})")
        if title is None:
            given["title"] = False                          # (the preset's title names its own years: a title is made from the data)
    if preset:
        if preset not in PRESETS:
            raise ValueError(f"no summary preset named {preset!r}; the presets are {', '.join(PRESETS)}")
        P = PRESETS[preset]
        story = P.get("story", "")
        placed = any(given[k] is not None for k in ("country", "region", "lat", "lon", "box"))
        for k in given:
            if given[k] is None and k in P and not (placed and k in ("country", "box", "title")):
                given[k] = P[k]
        if not placed:
            given["country"] = None
        if events == "all" and not years:
            events = P["events"]
    country, region, lat, lon, radius_km, box, theme, chart, title, baseline = (given[k] for k in ("country", "region", "lat", "lon", "radius_km", "box", "theme", "chart", "title", "baseline"))
    if title is False:
        title, story = None, ""
    chart = (chart or "events").lower()
    if chart not in CHARTS:
        raise ValueError(f"chart must be one of {', '.join(CHARTS)} (got {chart!r})")
    if orientation not in ("landscape", "portrait"):
        raise ValueError(f"orientation must be landscape or portrait (got {orientation!r})")
    if not 1 <= int(most) <= 20:
        raise ValueError("most must be between 1 and 20 events")
    outputs = FL.parse_outputs(outputs)
    th = T.get(theme, background=background, palette=palette)
    lay = MK.LAYOUTS[orientation]
    where = PL.locate(country, region, lat, lon, radius_km, box, aspect=lay["map"][2] / lay["map"][3], cache=cache)
    if preset and P.get("country") and not where.get("country"):
        where["country"] = P["country"]
    log(f"place: {where['label']} ({where['kind']})")
    evs = _pick_events(where, years, events, min_level, most, cache, log)
    if not evs:
        raise ValueError("no flood event of the databases touches this map in these years: widen the years, lower min_level, or list events yourself")
    use = FL.pick_route(route, project, log)
    g = s1.grid(where["box"], FL.MAX_CELLS[0 if fast else 1])
    inside = F.outline_mask(g, where.get("shape"))
    done, skipped = [], []
    count = np.zeros(g["shape"], "int16")
    seen_n = np.zeros(g["shape"], "int16")
    permanent, years_used, d = None, set(), None
    for ev in evs:
        if "after" in ev:
            after = FL.parse_window(ev["after"], "after")
            before = ev.get("before") or C.windows(dict(start=after[0], end=after[1]))[0]
            label = ev.get("name") or FL.nice_date(after[0])
        else:
            before, after = C.windows(ev)
            label = f"{FL.nice_date(ev['start'])}"
        if baseline:
            y = after[0][:4]
            before = (f"{y}-{baseline[0]}", f"{y}-{baseline[1]}")
        try:
            d = FL.prepare(where, before, after, polarisation, fast=fast, route=use, project=project, max_dates=3, cache=cache, log=log, grid=g)
            an = FL.analyse(d, method, change_db, threshold_db, log=log)
        except ValueError as ex:
            log(f"  skipped {label}: {ex}")
            skipped.append(dict(name=label, why=str(ex)))
            continue
        r = an["runs"][an["top"]]
        count += r["flood"]
        seen_n += r["seen"]
        permanent = d["permanent"]
        years_used |= set(d["years"])
        done.append(dict(name=label, id=ev.get("id"), date=r["date"], km2=F.area_km2(r["flood"], g, inside), flood=r["flood"], seen=r["seen"], track=d["track"], orbit=d["orbit"],
                         before=list(d["windows"]["before"]), after=list(d["windows"]["after"]), threshold_db=r["threshold"], source=ev.get("source"), url=ev.get("url")))
    if not done:
        raise ValueError("none of the events had Sentinel-1 pictures both before and after here: " + "; ".join(f"{s['name']}: {s['why']}" for s in skipped)[:400])
    done.sort(key=lambda e: e["date"])
    n = len(done)
    once = count > 0
    D = F.districts(g, where.get("isos") or [])
    rows = F.by_district(once, g, D, inside)
    by_count = [F.area_km2(count == k, g, inside) for k in range(1, n + 1)]
    nums = dict(events=[{k: v for k, v in e.items() if k not in ("flood", "seen")} for e in done], n_events=n, once_km2=F.area_km2(once, g, inside), every_km2=by_count[-1], by_count_km2=[round(v, 2) for v in by_count],
                outline_km2=F.area_km2(inside, g), permanent_km2=F.area_km2(permanent, g, inside), cell_m=g["cell_m"], skipped=skipped,
                districts=[dict(name=r["name"], km2=round(r["km2"], 2), share=round(r["share"], 4)) for r in rows[:12]])
    for e in nums["events"]:
        e["km2"] = round(e["km2"], 2)
    place = where["label"] if where["kind"] != "box" else (where.get("country") or where["label"])
    y0, y1 = done[0]["date"][:4], done[-1]["date"][:4]
    title = title or f"{place}: how often the water came, {y0}–{y1}" if y0 != y1 else title or f"{place}: the floods of {y0}"
    sub = (f"New water in {n} flood event{'s' if n != 1 else ''} seen by Sentinel-1 radar ({polarisation}), each against "
           + (f"the same part of its own year ({baseline[0]} to {baseline[1]})" if baseline else "the weeks before it")
           + f". Cells of {g['cell_m']:g} m. Water under trees and between buildings is not seen.")
    c = SH.colours(th)
    cmap = th.cmap("seq")
    shades = [cmap(0.25 + 0.75 * (k / max(1, n - 1)) if n > 1 else 0.8)[:3] for k in range(n)] if th.mood == "light" else [cmap(0.3 + 0.7 * (k / max(1, n - 1)) if n > 1 else 0.85)[:3] for k in range(n)]
    back = SH.radar_rgb(d["before_db"], th)
    back = 0.5 * back + 0.5 * T.rgb(c["radar_lo"] if th.mood == "dark" else c["radar_hi"])

    def picture(upto: int, flash: int | None = None, grow: float = 1.0) -> np.ndarray:
        """Frequency over the first ``upto`` events; event ``flash`` drawn in the flood colour on top."""
        rgb = back.copy()
        cnt = np.zeros(g["shape"], "int16")
        seen_k = np.zeros(g["shape"], "int16")
        for e in done[:upto]:
            cnt += e["flood"]
            seen_k += e["seen"]
        for k in range(1, n + 1):
            SH.paint(rgb, cnt == k, shades[k - 1], 0.95)
        # (a cell that some of the passes did not see cannot be counted fairly: veiled, and named in the key)
        SH.paint(rgb, (seen_k < max(1, upto)) & (seen_k > 0), c["unseen"], 0.8)
        SH.paint(rgb, seen_k == 0, c["unseen"], 1.0)
        SH.paint(rgb, permanent, c["permanent"], 0.95)
        if flash is not None:
            SH.paint(rgb, done[flash]["flood"], c["flood"], 0.9 * grow)
        return rgb

    creds = FL.credits_for(dict(years=sorted(years_used), route=use))
    srcs = sorted({e["source"] for e in done if e.get("source")})
    creds += [C.CREDITS[s] for s in srcs]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = name or f"sar_summary_{preset or FL.slug(where['label'])}"
    from .. import placenames as PN

    names = []
    top = [r["name"] for r in rows[:10]]
    for iso in where.get("isos") or []:
        for u in PN.units(iso, D["level"], cache):
            if u["name"] in top:
                names.append((u["name"], u["lat"], u["lon"], -top.index(u["name"])))
    names.sort(key=lambda q: -q[3])
    kicker = f"Flood frequency from radar · {n} events · {y0}–{y1}" if y0 != y1 else f"Flood frequency from radar · {n} events · {y0}"
    geo = [None]

    def panels(s):
        def draw(fr):
            x, y, w, h = s.panels["key"]
            fr.text(x, y + 16, "FLOODED IN HOW MANY OF THE EVENTS", 19, role="bold", colour=th.muted)
            bw = min(64, (w - 10) / n)
            from matplotlib.patches import Rectangle

            for k in range(n):
                fr.ax.add_patch(Rectangle((x + k * bw, y + 30), bw - 3, 22, fc=shades[k], ec=th.muted, lw=0.5, zorder=20))
                fr.text(x + k * bw + (bw - 3) / 2, y + 74, str(k + 1), 19, role="num", ha="center")
            s.key(fr, [(c["permanent"], "Permanent water (JRC)"), (c["unseen"], "Seen in only some events")], rect=(x, y + 84, w, 40), size=18, cols=2)
            step = max(1, back.shape[1] // 420)
            first, last = max(done, key=lambda e: e["km2"]), min(done, key=lambda e: e["km2"])
            pics = []
            for e in (last, first):
                p = back[::step, ::step].copy()
                SH.paint(p, permanent[::step, ::step], c["permanent"], 0.95)
                SH.paint(p, e["flood"][::step, ::step], c["flood"], 0.95)
                pics.append(p)
            s.thumbs(fr, pics, [f"Smallest · {last['name']}", f"Largest · {first['name']}"], heading="NEW WATER IN TWO OF THE EVENTS")
        return draw

    def moving(s, fr, upto: int, t: float, flash=None, caption=None):
        cnt = np.zeros(g["shape"], bool)
        for e in done[:upto]:
            cnt |= e["flood"]
        if flash is not None and t < 1:
            pass
        area = F.area_km2(cnt, g, inside)
        x, y, w, h = s.panels["big"]
        fr.fit_text(x, y + 88, FL.km2(area), 96, w, role="num", colour=th.accent)
        fr.text(x + 2, y + 124, f"held new water in at least one of {upto if upto < n else n} event{'s' if n != 1 else ''}", 21, colour=th.muted)
        fr.text(x + 2, y + 150, f"({100 * area / max(nums['outline_km2'], 1e-9):.0f} % of the map); {FL.km2(F.area_km2(count == n, g, inside)) if upto >= n else '...'} in every one", 21, colour=th.muted)
        if chart == "events":
            SH.bars(fr, s.panels["chart"], [(f"{e['name']}" if e["name"] != FL.nice_date(e["date"]) else FL.nice_date(e["date"]), e["km2"] * (t if i == upto - 1 and flash is not None else 1.0), "")
                                            for i, e in enumerate(done[:upto])], 1.0, title="NEW WATER IN EACH EVENT (date of the radar picture)", colour=c["flood"], most=8)
        else:
            SH.bars(fr, s.panels["chart"], [(q["name"], q["km2"], f"{100 * q['share']:.0f} %") for q in F.by_district(cnt, g, D, inside)], 1.0,
                    title="FLOODED AT LEAST ONCE, BY DISTRICT", colour=th.accent, most=6)
        if caption:
            FL.chip(s, fr, caption)

    def sheet_at(scale):
        s = SH.Sheet(where, g, th, orientation, scale, title, sub, kicker, creds, author, boundaries, names, cache=cache, log=log, geo=geo[0])
        geo[0] = s.geo
        s.static(panels(s))
        return s

    res = dict(numbers=nums, where={k: v for k, v in where.items() if k != "shape"}, frequency=count)
    sh = None
    if "poster" in outputs:
        sh = sheet_at(1.0 if fast else 2.0)
        fr = sh.frame_on(sh.compose(picture(n)))
        moving(sh, fr, n, 1.0)
        res["poster"] = fr.save(out_dir / f"{stem}.png")
        log(f"poster: {res['poster']}")
    if "video" in outputs or "gif" in outputs:
        quick = fast or "video" not in outputs          # (a GIF alone is made from the quick film: it is 640 pixels wide anyway)
        sf = 0.5 if quick else 1.0
        if sh is None or sh.scale != sf:
            sh = sheet_at(sf)
        fps = 15 if quick else 30
        mp4 = out_dir / f"{stem}.mp4"
        page = sh.compose(picture(0))
        film = MK.Film(mp4, page.shape[1::-1], fps=fps, crf=22 if quick else 19)

        def emit(pg, upto, t, flash, cap, repeat=1):
            fr = sh.frame_on(pg)
            moving(sh, fr, upto, t, flash, cap)
            film.add(fr.image(), repeat)
            fr.close()

        emit(page, 0, 0.0, None, "PERMANENT WATER", int(1.2 * fps))
        per = max(1.6, min(3.2, 24.0 / n))
        for i, e in enumerate(done):
            cap = f"{e['name'].upper()} · radar picture of {FL.nice_date(e['date'])}"
            m = int(0.45 * per * fps)
            for j in range(m):
                t = 0.5 - 0.5 * math.cos(math.pi * (j + 1) / m)
                emit(sh.compose(picture(i, i, t)), i + 1, t, i, cap)
            emit(sh.compose(picture(i, i, 1.0)), i + 1, 1.0, i, cap, int(0.35 * per * fps))
            emit(sh.compose(picture(i + 1)), i + 1, 1.0, None, cap, int(0.2 * per * fps) or 1)
        emit(sh.compose(picture(n)), n, 1.0, None, f"{n} EVENTS · {y0}–{y1}" if y0 != y1 else f"{n} EVENTS · {y0}", int(3.2 * fps))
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

        L = [dict(web.layer("Permanent water (JRC)", T.rgb(c["permanent"]), permanent, g["box"]), colour=c["permanent"])]
        freq_rgb = np.zeros(g["shape"] + (3,), "float32")
        for k in range(1, n + 1):
            freq_rgb[count == k] = shades[k - 1]
        L.append(web.layer(f"Flooded in 1 to {n} events (light to strong)", freq_rgb, once, g["box"]))
        for e in done:
            L.append(dict(web.layer(f"{e['name']} ({e['date']})", T.rgb(c["flood"]), e["flood"], g["box"], on=False), colour=c["flood"]))
        res["page"] = web.write(out_dir / f"{stem}.html", title, sub, g["box"], L, th, big=FL.km2(nums["once_km2"]), big_sub=f"held new water in at least one of the {n} events",
                                lines=[ln for lev in ("admin2", "admin1", "country") for ln in sh.geo["lines"].get(lev, [])],
                                rows=[(e["name"], e["date"], f"{e['km2']:,.0f}") for e in nums["events"]], head=("Event", "Radar picture", "New water, km²"), credits=creds, author=author, story=story,
                                fallback=Path(res["poster"]).name if "poster" in res else None)
    params = dict(preset=preset, country=country, region=region, lat=lat, lon=lon, radius_km=where.get("radius_km"), box=[round(float(v), 4) for v in box] if box is not None else None,
                  years=years, events=events if isinstance(events, str) else [e if isinstance(e, str) else e.get("id") or e.get("name") for e in events], min_level=min_level, most=most,
                  baseline=list(baseline) if baseline else None, polarisation=polarisation, method=method, change_db=change_db, threshold_db=threshold_db, route=route, theme=th.name,
                  background=background, palette=palette, chart=chart, icon=icon, boundaries=boundaries, orientation=orientation, outputs=list(outputs), fast=bool(fast), author=author, name=name, data=data)
    cmd = ["python -m gismaps.sar summary"]
    if preset:
        cmd.append(f"--preset {preset}")
        if data == "latest" and years:                      # (the events the newest-data run found, so the command repeats it exactly)
            cmd.append(f"--years {'-'.join(str(v) for v in years)} --events " + ",".join(e["id"] for e in nums["events"] if e.get("id")))
    else:
        cmd.append(f"--lat {lat:g} --lon {lon:g} --radius-km {where['radius_km']:g}" if lat is not None else (f'--country "{country}"' + (f' --region "{region}"' if region else "")) if country
                   else "--box " + ",".join(f"{v:g}" for v in box))
        if years:
            cmd.append(f"--years {years if isinstance(years, (str, int)) else '-'.join(str(v) for v in years)}")
        cmd.append("--events " + (events if isinstance(events, str) else ",".join(str(e) for e in params["events"])))
    if th.name != P.get("theme", "classic_dark"):
        cmd.append(f"--theme {th.name}")
    if chart != P.get("chart", "events"):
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
    record = dict(explorer="sar_summary", title=title, subtitle=sub, story=story, command=res["command"], parameters=params,
                  data_version=dict(mode=data, run_date=__import__("datetime").date.today().isoformat(), radar_pictures=[e["date"] for e in nums["events"]],
                                    event_lists_asked=__import__("datetime").date.today().isoformat() if not preset or data == "latest" else None),
                  place=dict(label=where["label"], kind=where["kind"], box=[round(v, 5) for v in where["box"]], centre=[round(v, 5) for v in where["centre"]], countries=where.get("isos", [])),
                  data=dict(radar="Sentinel-1 IW GRD (see gismaps.sar.floods)", route=use, event_lists=[C.CREDITS[s] for s in srcs]),
                  numbers=nums, how_counted="Each event as in gismaps.sar.floods (peak date of its window); cells of the grid inside the outline; area of a cell from its latitude.",
                  credits=creds, author=credit.author_line(author), files={k: Path(res[k]).name for k in ("poster", "gif", "video", "page") if k in res})
    res["json"] = out_dir / f"{stem}.json"
    res["json"].write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    res["record"] = record
    return res
