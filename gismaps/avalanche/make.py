"""gismaps.avalanche.make: one call that makes the poster, the film, the GIF and the layer page of a mountain.

    from gismaps.avalanche import make_avalanche
    made = make_avalanche(preset="himlung_2026", outputs=("poster", "video", "gif", "page"))
    made = make_avalanche("Mont Blanc", event_day="2024-12-22", point=(45.9237, 6.8694), point_label="Chamonix")
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

from .. import credit as _credit
from ..look import mapkit
from ..look import themes as T
from . import draw as D
from . import presets as PR
from . import sources as S
from .film import Movie
from .project import Project, Spec, nice_day

LAYERS = ("terrain", "precip", "snow", "slope", "satellite", "labels")
CHARTS = ("bars", "timeline", "area_stack")
OUTPUTS = ("poster", "video", "gif", "page")
MAX_FILM_MB = 14.5                                             # the film is kept under this size
SIZES = {"FAST": dict(size=(960, 540), fps=15, ss=2), "FULL": dict(size=(1920, 1080), fps=30, ss=2)}
PAGE_LAYERS = (("terrain", "Shaded relief"), ("slope", "Slope 30° to 45°"), ("snow", "Estimated new snow"),
               ("before", "Sentinel-2 before"), ("after", "Sentinel-2 after"))


def build_spec(place=None, preset=None, lat=None, lon=None, event_day=None, point=None, point_label="", days_before=5, days_after=1,
               box_km=(30.0, 24.0), theme=None, vertical=None, tz_hours=0.0, tz_name="UTC", s2_dates=(), background=None, palette=None,
               chart=None, log=print) -> Spec:
    """The choices of a film as a ``Spec``: a preset, or a place by name or by latitude and longitude with a day."""
    s2_dates = tuple(str(d or "")[:10] for d in s2_dates) if s2_dates and any(s2_dates) else ()
    for d in (event_day, *s2_dates):
        if d:
            try:
                __import__("datetime").date.fromisoformat(str(d)[:10])
            except ValueError:
                raise ValueError(f"{d!r} is not a day: write it as YYYY-MM-DD, for example 2026-09-27") from None
    if box_km and not (8 <= float(box_km[0]) <= 80 and 8 <= float(box_km[1]) <= 80):
        raise ValueError("the box must be between 8 and 80 km in both directions (larger boxes need too many height points)")
    if vertical is not None and not 0.5 <= float(vertical) <= 5:
        raise ValueError("vertical exaggeration must be between 0.5 and 5 (1 = true scale)")
    if theme and theme not in __import__("gismaps.look.themes", fromlist=["x"]).names():
        raise ValueError(f"no look called {theme!r}: choose one of {', '.join(__import__('gismaps.look.themes', fromlist=['x']).names())}")
    if background and background not in T.BACKGROUNDS:
        raise ValueError(f"no background called {background!r}: choose one of {', '.join(T.BACKGROUNDS)}")
    if palette and palette not in T.PALETTES:
        raise ValueError(f"no palette called {palette!r}: choose one of {', '.join(T.PALETTES)}")
    if chart and chart not in CHARTS:
        raise ValueError(f"no chart called {chart!r}: choose one of {', '.join(CHARTS)}")
    look = dict(background=background or "", palette=palette or "", chart=chart or "bars")
    if preset:
        sp = PR.spec(preset, theme=theme, vertical=vertical, **{k: v for k, v in look.items() if v and v != "bars"})
        if s2_dates:
            sp.s2_ids, sp.s2_dates = (), s2_dates
            sp.__post_init__()
        return sp
    if not event_day:
        raise ValueError("give event_day='YYYY-MM-DD' (the weather shown ends one day after it)")
    if lat is None or lon is None:
        if not place:
            raise ValueError("give a place name, or lat and lon, or a preset")
        lat, lon, found = S.geocode(place)
        log(f"{place!r} found: {found} at {lat:.4f}, {lon:.4f} (OpenStreetMap Nominatim)")
    return Spec(name=place or f"{lat:.3f}, {lon:.3f}", lat=float(lat), lon=float(lon), event_day=str(event_day)[:10], point=point,
                point_label=point_label, days_before=int(days_before), days_after=int(days_after), box_km=tuple(box_km),
                theme=theme or "nordic_light", vertical=float(vertical or 1.0), tz_hours=float(tz_hours), tz_name=tz_name, s2_dates=s2_dates, **look)


def command(spec: Spec, outputs, mode: str, preset: str | None, author, layers=LAYERS, orientation: str = "landscape", scenes=None) -> str:
    """The command line that makes the same outputs again."""
    out = ["python -m gismaps.avalanche make"]
    if preset:
        out.append(f"--preset {preset}")
        if spec.theme != PR.PRESETS[preset].get("theme", "nordic_light"):
            out.append(f"--theme {spec.theme}")
        if spec.vertical != PR.PRESETS[preset].get("vertical", 1.0):
            out.append(f"--vertical {spec.vertical:g}")
    else:
        out += [f'--place "{spec.name}"', f"--lat {spec.lat:.4f} --lon {spec.lon:.4f}", f"--date {spec.event_day}",
                f"--days-before {spec.days_before} --days-after {spec.days_after}", f"--box-km {spec.box_km[0]:g},{spec.box_km[1]:g}",
                f"--theme {spec.theme}"] + ([f"--vertical {spec.vertical:g}"] if spec.vertical != 1 else [])
        if spec.point:
            out.append(f'--point {spec.point[0]:.4f},{spec.point[1]:.4f} --point-label "{spec.point_label}"')
        if spec.tz_hours:
            out.append(f'--tz {spec.tz_hours:g} --tz-name "{spec.tz_name}"')
    for flag, val in (("--background", spec.background), ("--palette", spec.palette), ("--chart", spec.chart if spec.chart != "bars" else "")):
        if val:
            out.append(f"{flag} {val}")
    if any(spec.s2_dates):
        out.append(f"--s2-dates {spec.s2_dates[0]},{spec.s2_dates[1]}")
    if tuple(l for l in LAYERS if l in layers) != LAYERS:
        out.append("--layers " + ",".join(l for l in LAYERS if l in layers))
    if orientation != "landscape":
        out.append(f"--orientation {orientation}")
    if scenes:
        out.append("--scenes " + ",".join(scenes))
    out.append(f"--outputs {','.join(outputs)} --size {mode}")
    if author is None:
        out.append("--no-author")
    elif author != _credit.AUTHOR:
        out.append(f'--author "{author}"')
    return " ".join(out)


# ------------------------------------------------------------------------------------------------------- the film
def render_frames(movie: Movie, a: int, b: int, folder: Path, log=None) -> None:
    """Write frames ``a`` ... ``b - 1`` of a film as JPEG files (one process of a parallel run does this)."""
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(a, b):
        f = folder / f"f_{i:05d}.jpg"
        if not f.exists():
            tmp = folder / f"f_{i:05d}.part"
            Image.fromarray(movie.frame(i)).save(tmp, "JPEG", quality=95, subsampling=0)
            tmp.replace(f)
        if log and (i - a) % 30 == 0:
            log(f"    frame {i} of {movie.n}")


def film(project: Project, path: Path, mode: str = "FAST", author=_credit.AUTHOR, workers: int = 1, log=print, orientation: str = "landscape",
         scenes=None) -> Path:
    """Write the film. ``workers`` > 1 makes the frames in that many processes at once (each reads the work folder)."""
    cfg = dict(SIZES[mode])
    if orientation == "portrait":
        cfg["size"] = cfg["size"][::-1]
    movie = Movie(project, cfg["size"], cfg["fps"], cfg["ss"], author, scenes=scenes)
    t0 = time.perf_counter()
    log(f"film: {movie.n} frames of {cfg['size'][0]} x {cfg['size'][1]} at {cfg['fps']} per second ({movie.n / cfg['fps']:.0f} s); "
        f"scenes: {', '.join(n for n, _ in movie.scenes)}")
    crf = 21 if mode == "FULL" else 23
    if workers <= 1:
        out = mapkit.Film(path, cfg["size"], cfg["fps"], crf=crf)
        for i in range(movie.n):
            out.add(movie.frame(i))
            if i % 45 == 0:
                log(f"  frame {i} of {movie.n} ({time.perf_counter() - t0:.0f} s)")
        out.close()
    else:
        folder = S.work(project.key) / f"frames_{mode.lower()}_{project.spec.theme}_{orientation}"
        shutil.rmtree(folder, ignore_errors=True)                # never mix frames of an earlier, different run
        folder.mkdir(parents=True, exist_ok=True)
        spec_file = folder / "spec.json"
        spec_file.write_text(json.dumps(project.spec.to_json()), encoding="utf-8")
        # the scenes cost very different amounts of work: deal the frames out in short runs, turn by turn
        run = 20
        chunks = [(a, min(a + run, movie.n)) for a in range(0, movie.n, run)]
        jobs = []
        for wk in range(workers):
            mine = chunks[wk::workers]
            lst = folder / f"ranges_{wk}.json"
            lst.write_text(json.dumps(mine), encoding="utf-8")
            cmd = [sys.executable, "-m", "gismaps.avalanche", "frames", "--spec", str(spec_file), "--size", mode, "--ranges", str(lst),
                   "--dir", str(folder), "--layers", ",".join(project.layers), "--orientation", orientation] + (
                       ["--scenes", ",".join(scenes)] if scenes else [])
            cmd += ["--no-author"] if author is None else ["--author", str(author)]
            env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
            jobs.append(subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=env))
        while any(j.poll() is None for j in jobs):
            time.sleep(15)
            log(f"  {len(list(folder.glob('f_*.jpg')))} of {movie.n} frames ({time.perf_counter() - t0:.0f} s)")
        for j in jobs:
            if j.returncode:
                raise RuntimeError("a frame process failed: " + j.stderr.read().decode("utf-8", "replace")[-800:])
        for q in (crf, crf + 2, crf + 4, crf + 6, crf + 9):       # the film must stay under MAX_FILM_MB: compress a little more if needed
            subprocess.run([mapkit.ffmpeg_exe(), "-v", "error", "-y", "-framerate", str(cfg["fps"]), "-i", str(folder / "f_%05d.jpg"),
                            "-c:v", "libx264", "-preset", "slow", "-pix_fmt", "yuv420p", "-crf", str(q), "-movflags", "+faststart", str(path)], check=True)
            if path.stat().st_size <= MAX_FILM_MB * 1e6:
                break
        shutil.rmtree(folder, ignore_errors=True)
    q = crf
    while path.stat().st_size > MAX_FILM_MB * 1e6 and q < crf + 10:      # (a film written in one pass: compress it again if it is too large)
        q += 3
        tmp = path.with_name(path.stem + "_small.mp4")
        subprocess.run([mapkit.ffmpeg_exe(), "-v", "error", "-y", "-i", str(path), "-c:v", "libx264", "-preset", "slow", "-pix_fmt", "yuv420p",
                        "-crf", str(q), "-movflags", "+faststart", str(tmp)], check=True)
        if tmp.stat().st_size < path.stat().st_size:
            tmp.replace(path)
        else:
            tmp.unlink()
    log(f"film written: {path} ({path.stat().st_size / 1e6:.1f} MB, {time.perf_counter() - t0:.0f} s)")
    return path


# ------------------------------------------------------------------------------------------------------ the poster
def _inset(project: Project, size) -> Image.Image:
    """A small map of the country with the district and the place."""
    th, A = project.theme, project.admin
    w, h = size
    im = Image.new("RGBA", (w, h), D.rgb(th.bg) + (255,))
    pen = D.Pen(im, th, k=w / 620.0)
    c = A["country_outline"]
    if c.shape[0] < 3:
        s, n, w0, e = project.spec.region_box
        c = np.array([[w0, s], [e, s], [e, n], [w0, n]], dtype=np.float32)
    lo0, lo1, la0, la1 = float(c[:, 0].min()), float(c[:, 0].max()), float(c[:, 1].min()), float(c[:, 1].max())
    kx = np.cos(np.radians((la0 + la1) / 2))
    sc = min((w * 0.9) / ((lo1 - lo0) * kx), (h * 0.66) / (la1 - la0))
    ox, oy = w / 2 - (lo0 + lo1) / 2 * kx * sc, h * 0.56 + (la0 + la1) / 2 * sc

    def xy(a):
        return [(ox + float(x) * kx * sc, oy - float(y) * sc) for x, y in a]

    pen.d.polygon(xy(c), fill=D.rgb(th.land) + (255,), outline=D.rgb(th.coast) + (255,))
    pen.line(xy(c) + xy(c[:1]), th.coast, 2.2)
    d = A["district_outline"]
    if d.shape[0] > 2:
        pen.d.polygon(xy(d), fill=D.rgb(T.mix(th.accent, th.bg, 0.55)) + (255,), outline=D.rgb(th.accent) + (255,))
    sp = project.spec
    px, py = xy([(sp.centre[1], sp.centre[0])])[0]
    pen.ring(px, py, 9, th.accent, 3.5, fill=th.bg)
    pen.text(18 * pen.k, 14 * pen.k, project.country.upper(), 22, "bold", th.ink)
    place = sp.name + (f" · {project.district} district" if project.district else "")
    pen.text(18 * pen.k, 44 * pen.k, place, 19, "body", th.muted)
    return im


def poster(project: Project, path: Path, author=_credit.AUTHOR, log=print) -> Path:
    """The poster (2000 x 2828 pixels): the mountain in 3-D with the steep band, the storm, the satellite pair, the facts."""
    P, sp, th = project, project.spec, project.theme
    W, H = 2000, 2828
    im = Image.new("RGBA", (W, H), D.rgb(th.bg) + (255,))
    pen = D.Pen(im, th, k=1.0)
    m = 70
    mv = Movie(P, (1860, 980), 30, 2, author)
    pen.text(m, 66, f"{sp.name} · {P.country}".upper(), 26, "bold", th.accent)
    facts = sp.facts or {}
    head = facts.get("headline") or f"{sp.name}, {nice_day(sp.event_day)}"
    y = 108
    for ln in pen.wrap(head, 78, W - 2 * m, "title"):
        pen.text(m, y, ln, 78, "title", th.ink)
        y += 94
    y = pen.para(m, y + 6, "The mountain, the slopes where slab avalanches can start, and the storm of "
                 f"{nice_day(sp.days[0], False)} to {nice_day(sp.days[1])}, from open data", 32, W - 2 * m, colour=th.muted) + 22
    # ---- the main picture
    main = mv.still("slope" if "slope" in P.layers else "terrain")
    im.paste(Image.fromarray(main), (m, int(y)))
    pen.d.rectangle((m, y, m + 1860, y + 980), outline=D.rgb(th.border) + (255,), width=2)
    kx, ky = m + 1860 - 300, y + 24
    if "slope" in P.layers:
        pen.panel((kx - 20, ky - 12, m + 1860 - 20, ky + 150), th.bg, 0.9)
        pen.text(kx, ky, "slope angle", 22, "bold", th.ink)
        pen.key(kx, ky + 38, [(c, f"{lo:.0f}° to {hi:.0f}°") for lo, hi, c in P.slope_classes()], size=21, gap=34)
    chip = mv.chip(P.T) + f" · looking {('north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west')[int(((mv.cam_main.azimuth % 360) + 22.5) // 45) % 8]}"
    pen.panel((m + 16, y + 980 - 58, m + 40 + pen.width(chip, 21), y + 980 - 16), th.bg, 0.88, radius=10)
    pen.text(m + 28, y + 980 - 37, chip, 21, "body", th.muted, "lm")
    y += 980 + 30
    # ---- row: inset, storm chart
    rh = 400
    ins = _inset(P, (600, rh))
    im.paste(ins.convert("RGB"), (m, int(y)))
    pen.d.rectangle((m, y, m + 600, y + rh), outline=D.rgb(th.border) + (255,), width=2)
    if P.series is not None:
        cm = Movie(P, (1920, 1080), 30, 1, author)
        cm._chart_box = lambda: (m + 640, y, m + 1860, y + rh)
        cm._chart(im, P.series["precip"].size - 1, 1.0, static=True, k=0.82)
        pen.d.rectangle((m + 640, y, m + 1860, y + rh), outline=D.rgb(th.border) + (255,), width=2)
    y += rh + 30
    # ---- row: satellite pair
    if P.s2 is not None:
        sw, sh = 915, 440
        for j, tag in enumerate(("before", "after")):
            st = mv.still(tag, labels=False, size=(sw, sh))
            x = m + j * (sw + 30)
            im.paste(Image.fromarray(st), (x, int(y)))
            pen.d.rectangle((x, y, x + sw, y + sh), outline=D.rgb(th.border) + (255,), width=2)
            cap = f"Sentinel-2 {tag} · {nice_day(S.text(P.s2['date_' + tag]))} · snow on {float(P.s2['snow_' + tag]) * 100:.0f}% of the clear ground"
            pen.panel((x + 14, y + sh - 56, x + 38 + pen.width(cap, 21, "bold"), y + sh - 14), th.bg, 0.9, radius=10)
            pen.text(x + 26, y + sh - 35, cap, 21, "bold", th.ink, "lm")
        y += sh + 30
    # ---- facts
    lines = facts.get("lines") or [f"Summit {P.summit_z:,.0f} m. {P.band_share * 100:.0f}% of the {sp.box_km[0]:g} km by {sp.box_km[1]:g} km box lies between 30° and 45°."]
    if P.series is not None:
        lines = list(lines) + [f"Weather model (GFS analysis, 27-km cells) at {sp.point_label or sp.name}: {P.series['total']:,.0f} mm of water in "
                               f"{sp.days_before + sp.days_after + 1} days, about {P.series['snow_total']:,.0f} mm of it as snow by the 1 °C rule. An estimate, not a measurement."]
    for ln in lines:
        pen.d.ellipse((m, y + 12, m + 10, y + 22), fill=D.rgb(th.accent) + (255,))
        y = pen.para(m + 28, y, ln, 25, W - 2 * m - 28, colour=th.ink, gap=1.3) + 6
    if facts.get("remembrance"):
        y = pen.para(m, y + 10, facts["remembrance"], 32, W - 2 * m, role="title", colour=th.ink) + 4
    # ---- credits
    cred = list(P.credits("dem", "s2", "gfs", "osm", "borders"))
    if facts.get("sources"):
        cred.insert(0, "Facts: " + "; ".join(facts["sources"]) + ". " + facts.get("position_note", ""))
    yb = H - 36
    al = _credit.author_line(author)
    if al:
        pen.text(W - m, yb, al, 22, "bold", th.ink, "rs")
    rows = []
    for c in cred:
        rows += pen.wrap(c, 17.5, W - 2 * m - (pen.width(al, 22, "bold") + 40 if al else 0))
    for j, r in enumerate(rows[::-1]):
        pen.text(m, yb - j * 24, r, 17.5, "body", th.muted, "ls")
    if y > yb - len(rows) * 24 - 10:
        log(f"  note: the poster text is long ({y:.0f} px reaches the credits at {yb - len(rows) * 24:.0f} px)")
    im.convert("RGB").save(path, "PNG", optimize=True)
    log(f"poster written: {path} ({path.stat().st_size / 1e6:.1f} MB)")
    return path


# ------------------------------------------------------------------------------------------------------- the page
def page(project: Project, folder: Path, author=_credit.AUTHOR, size=(1280, 720), log=print) -> Path:
    """A page to look around the mountain: three views by five layers as pictures, switched with plain HTML and CSS
    (radio buttons; no script). Returns the path of ``index.html``."""
    P, sp, th = project, project.spec, project.theme
    folder.mkdir(parents=True, exist_ok=True)
    mv = Movie(P, size, 30, 2, author)
    views = (("wide", "From afar", mv.cam_wide), ("main", "The valley", mv.cam_main), ("close", "Close to the point" if sp.point else "Closer", mv.cam_close))
    layers = [(k, n) for k, n in PAGE_LAYERS if (k != "snow" or P.gfs is not None) and (k not in ("before", "after") or P.s2 is not None)
              and (k != "slope" or "slope" in P.layers)]
    for vk, _, cam in views:
        for lk, _ in layers:
            img = mv.still(lk, cam)
            Image.fromarray(img).save(folder / f"{vk}_{lk}.jpg", "JPEG", quality=84, optimize=True)
    css = [f"body{{margin:0;background:{th.bg};color:{th.ink};font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}}",
           ".wrap{max-width:1280px;margin:0 auto;padding:16px}", "h1{font-size:1.5rem;margin:.2em 0}", f"p{{color:{th.muted};line-height:1.45}}",
           "input[type=radio]{position:absolute;opacity:0}", ".bar{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}",
           f".bar label{{border:2px solid {th.border};border-radius:999px;padding:8px 14px;cursor:pointer;font-size:.95rem;background:{th.land}}}",
           f".stage{{position:relative;aspect-ratio:16/9;background:{th.bg};border-radius:10px;overflow:hidden}}", ".sw{display:inline-block;width:.9em;height:.9em;border-radius:2px;margin:0 .25em 0 .5em;vertical-align:-.08em}",
           ".stage img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:none}",
           f".cred{{font-size:.8rem;color:{th.muted}}}", ".note{font-size:.9rem}"]
    for vk, _, _ in views:
        for lk, _ in layers:
            css.append(f"#l-{lk}:checked~#v-{vk}:checked~.stage .{vk}-{lk}{{display:block}}")
    for lk, _ in layers:
        css.append(f"#l-{lk}:checked~.bar label[for=l-{lk}]{{background:{th.ink};color:{th.bg};border-color:{th.ink}}}")
        css.append(f"#l-{lk}:focus-visible~.bar label[for=l-{lk}]{{outline:3px solid {th.accent}}}")
    for vk, _, _ in views:
        css.append(f"#v-{vk}:checked~.bar label[for=v-{vk}]{{background:{th.accent};color:#fff;border-color:{th.accent}}}")
        css.append(f"#v-{vk}:focus-visible~.bar label[for=v-{vk}]{{outline:3px solid {th.ink}}}")
    h = ["<!doctype html>", '<html lang="en"><head><meta charset="utf-8">', '<meta name="viewport" content="width=device-width,initial-scale=1">',
         f"<title>{sp.name}: 3-D layers</title>", "<style>" + "\n".join(css) + "</style></head><body><div class=\"wrap\">",
         f"<h1>{sp.name}, {P.country}: the mountain in 3-D</h1>",
         f"<p class=\"note\">Choose a layer and a view. Every picture is made in Python from open data ({mv.chip(P.T)}).</p>"]
    for j, (lk, _) in enumerate(layers):
        h.append(f'<input type="radio" name="layer" id="l-{lk}"{" checked" if j == (1 if len(layers) > 1 else 0) else ""}>')
    for j, (vk, _, _) in enumerate(views):
        h.append(f'<input type="radio" name="view" id="v-{vk}"{" checked" if j == 1 else ""}>')
    h.append('<div class="bar" aria-label="layer">' + "".join(f'<label for="l-{lk}">{ln}</label>' for lk, ln in layers) + "</div>")
    h.append('<div class="bar" aria-label="view">' + "".join(f'<label for="v-{vk}">{vn}</label>' for vk, vn, _ in views) + "</div>")
    h.append('<div class="stage">' + "".join(f'<img class="{vk}-{lk}" src="{vk}_{lk}.jpg" loading="lazy" alt="{ln}, {vn.lower()}">'
                                              for vk, vn, _ in views for lk, ln in layers) + "</div>")
    key = "".join(f'<span class="sw" style="background:{c}"></span>{lo:.0f}° to {hi:.0f}°' for lo, hi, c in P.slope_classes())
    notes = [f"<b>Slope 30° to 45°</b>:{key}. Where slab avalanches can start: it shows where release is possible, not where it happened."]
    if P.gfs is not None:
        notes.append(f"<b>Estimated new snow</b>: precipitation of the GFS analysis from {nice_day(sp.days[0], False)} to {nice_day(sp.days[1])}, counted as snow where "
                     "the air at the ground is at or below 1 °C (fixed lapse rate of 6.5 °C per km). One model cell is about 27 km wide: an estimate.")
    if P.s2 is not None:
        notes.append(f"<b>Sentinel-2</b>: true colour, {nice_day(S.text(P.s2['date_before']))} and {nice_day(S.text(P.s2['date_after']))}.")
    h.append("<p class=\"note\">" + "<br>".join(notes) + "</p>")
    al = _credit.author_line(author)
    h.append("<p class=\"cred\">" + (f"<b>{al}</b><br>" if al else "") + "<br>".join(P.credits("dem", "s2", "gfs", "osm")) + "</p>")
    h.append("</div></body></html>")
    out = folder / "index.html"
    out.write_text("\n".join(h), encoding="utf-8")
    mb = sum(f.stat().st_size for f in folder.iterdir()) / 1e6
    log(f"layer page written: {out} ({len(views) * len(layers)} pictures, {mb:.1f} MB)")
    return out


# ------------------------------------------------------------------------------------------------------- one call
def make_avalanche(place=None, preset=None, lat=None, lon=None, event_day=None, point=None, point_label="", days_before=5, days_after=1,
                   box_km=(30.0, 24.0), layers=LAYERS, theme=None, vertical=None, tz_hours=0.0, tz_name="UTC", outputs=("poster",),
                   mode="FAST", out_dir=None, author=_credit.AUTHOR, source="auto", workers=1, s2_dates=(), orientation="landscape",
                   background=None, palette=None, chart=None, scenes=None, log=print) -> dict:
    """Make the poster, the film, the GIF and the layer page of a mountain and a span of days.

    place, lat, lon   the mountain: a name (looked up in OpenStreetMap) or its latitude and longitude
    preset            an event of the gallery instead (``gismaps.avalanche.presets.names()``)
    event_day         "YYYY-MM-DD"; the weather shown runs from ``days_before`` days before it to ``days_after`` after
    point             (lat, lon) of a place of interest below the mountain; ``point_label`` its name
    box_km            (east-west, north-south) size of the 3-D box
    layers            any of "terrain", "precip" (the storm over the region), "snow" (estimated snowfall on the mountain),
                      "slope" (the 30-45 degree band), "satellite" (Sentinel-2 pair), "labels" (names of peaks and villages)
    s2_dates          (day before, day after): take the Sentinel-2 scenes nearest to these days instead of searching
    orientation       "landscape" (16:9) or "portrait" (9:16) film
    scenes            a shorter cut: only these scenes, in the film's order (any of "open", "region", "mountain", "storm",
                      "slope", "satellite", "close"); None = the whole film
    theme             a look of ``gismaps.look.themes`` ("nordic_light", "ink_wash", "paper_atlas", ...); default "nordic_light"
    background        the kind of ground behind the terrain, one of ``themes.BACKGROUNDS`` (default: flat, in the theme's colour)
    palette           the colours of the rain and snow layers, a key of ``themes.PALETTES`` (default: this film's blues)
    chart             the chart of the storm scene: "bars" (default), "timeline" or "area_stack"
    outputs           any of "poster", "video", "gif", "page"
    mode              "FAST" (960 x 540, 15 frames a second, 60-m heights) or "FULL" (1920 x 1080, 30, 30-m heights)
    author            the name in "Map created by ..."; None leaves the line out
    source            "auto", "live" or "shipped" (see ``gismaps.avalanche.sources.get``)
    workers           processes that make film frames at the same time

    Returns a dict: "poster", "video", "gif", "page" (paths or None), "project", "spec", "command", "facts", "numbers".
    """
    bad = [o for o in outputs if o not in OUTPUTS]
    if bad or mode not in SIZES:
        raise ValueError(f"outputs must be among {OUTPUTS} and mode FAST or FULL")
    if orientation not in ("landscape", "portrait"):
        raise ValueError("orientation must be landscape or portrait")
    names = ("open", "region", "mountain", "storm", "slope", "satellite", "close")
    if scenes and any(s not in names for s in scenes):
        raise ValueError(f"scenes must be among {', '.join(names)}")
    scenes = tuple(s for s in names if s in scenes) if scenes else None
    layers = list(layers) + (["precip", "snow"] if "storm" in layers else [])
    unknown = [l for l in layers if l not in LAYERS + ("storm",)]
    if unknown:
        raise ValueError(f"no layer called {unknown[0]!r}: choose among {', '.join(LAYERS)}")
    layers = tuple(l for l in LAYERS if l in layers or l == "terrain")
    spec = build_spec(place, preset, lat, lon, event_day, point, point_label, days_before, days_after, box_km, theme, vertical, tz_hours, tz_name,
                      s2_dates, background, palette, chart, log)
    out = Path(out_dir) if out_dir else Path("out")
    out.mkdir(parents=True, exist_ok=True)
    P = Project(spec, fast=mode == "FAST", source=source, layers=layers, log=log)
    stem = f"avalanche_{spec.key}" + ("" if spec.theme == "nordic_light" else f"_{spec.theme}") + "".join(
        f"_{v}" for v in (spec.background, spec.palette, spec.chart if spec.chart != "bars" else "") if v) + ("" if orientation == "landscape" else "_portrait")
    made = dict(poster=None, video=None, gif=None, page=None, project=P, spec=spec, facts=spec.facts, notes=P.notes,
                command=command(spec, outputs, mode, preset, author, layers, orientation, scenes))
    if "poster" in outputs:
        made["poster"] = poster(P, out / f"{stem}_poster.png", author, log)
    if "video" in outputs or "gif" in outputs:
        mp4 = film(P, out / f"{stem}.mp4", mode, author, workers, log, orientation, scenes)
        made["video"] = mp4
        if "gif" in outputs:
            made["gif"] = mapkit.gif_from(mp4, out / f"{stem}.gif", max_mb=5.0, width=560, fps=8)
            log(f"GIF written: {made['gif']} ({made['gif'].stat().st_size / 1e6:.1f} MB)")
    if "page" in outputs:
        made["page"] = page(P, out / f"{stem}_page", author, (960, 540) if mode == "FAST" else (1280, 720), log)
    made["numbers"] = numbers(P)
    (out / f"{stem}.json").write_text(json.dumps(record(P, made, mode, outputs), indent=1), encoding="utf-8")
    return made


def look_stills(P: Project, folder: Path, themes=None, size=(640, 360), author=_credit.AUTHOR, log=print) -> dict:
    """One small picture per look: the storm scene of the film in every theme (``<folder>/<theme>.jpg``).

    Nothing is read again: the same project is drawn with another theme each time. Returns {theme: path}.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    keep, out = P.theme, {}
    for name in (themes or T.names()):
        P.theme = T.get(name, background=P.spec.background or None, palette=P.spec.palette or None)
        mv = Movie(P, (960, 540), 15, 2, author)                 # drawn at the FAST film size, then made smaller
        names = [n for n, _ in mv.scenes]
        k = names.index("storm") if "storm" in names else names.index("mountain")
        i = mv.starts[k] + int(round((mv.scenes[k][1] - 2.0) * mv.fps))
        Image.fromarray(mv.frame(i)).resize((int(size[0]), int(size[1])), Image.LANCZOS).save(folder / f"{name}.jpg", "JPEG", quality=84, optimize=True)
        out[name] = folder / f"{name}.jpg"
    P.theme = keep
    log(f"look pictures written: {len(out)} themes in {folder}")
    return out


def look_sheet(stills: dict, cols: int = 3) -> np.ndarray:
    """The look pictures side by side, each with its name on a strip above it: one picture to choose from."""
    from PIL import ImageDraw

    ims = [(k, Image.open(v).convert("RGB")) for k, v in stills.items()]
    w, h = ims[0][1].size
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * (h + 30)), "white")
    d = ImageDraw.Draw(sheet)
    for j, (k, im) in enumerate(ims):
        x, y = (j % cols) * w, (j // cols) * (h + 30)
        d.text((x + 8, y + 8), f'theme="{k}"', fill=(20, 20, 20))
        sheet.paste(im, (x, y + 30))
    return np.asarray(sheet)


def numbers(P: Project) -> dict:
    """The numbers the pictures print, in one place."""
    sp = P.spec
    n = {"summit_m": round(P.summit_z), "point_m": round(P.point_z) if P.point_z else None, "steep_band_share": round(P.band_share, 3),
         "grid": list(P.T.shape), "grid_step_m": round(P.T.dx, 1), "vertical": P.T.vertical}
    if P.series is not None:
        n.update(precip_mm=round(P.series["total"], 1), snow_mm=round(P.series["snow_total"], 1), model_ground_m=round(float(P.series["zs"])),
                 weather_days=list(sp.days))
    if P.s2 is not None:
        n.update(s2_before=S.text(P.s2["id_before"]), s2_after=S.text(P.s2["id_after"]), snow_before=round(float(P.s2["snow_before"]), 3),
                 snow_after=round(float(P.s2["snow_after"]), 3))
    if P.line is not None:
        n.update(line_drop_m=round(P.line["drop"]), line_length_m=round(P.line["length"]), line_start_slope=round(P.line["start_slope"], 1))
    return n


def record(P: Project, made: dict, mode: str, outputs) -> dict:
    """What was made and from what: the command, the choices, the data versions, the facts with their sources."""
    import importlib.metadata as md

    def ver(p):
        try:
            return md.version(p)
        except md.PackageNotFoundError:
            return None

    return {"command": made["command"], "mode": mode, "outputs": list(outputs), "spec": P.spec.to_json(), "numbers": numbers(P),
            "data": {"heights": "Copernicus DEM GLO-30 (2021 release), AWS Open Data bucket copernicus-dem-30m",
                     "regional relief": "ETOPO 2022 v1, 60 arc-seconds (NOAA NCEI)", "weather": "NOAA GFS analysis, dynamical.org store v0.1.0, hourly, 0.25 degrees",
                     "satellite": "Sentinel-2 L2A, Earth Search STAC v1 (Element 84)", "names": "OpenStreetMap (Overpass API)",
                     "borders": S.text(P.admin["credit"])},
            "packages": {p: ver(p) for p in ("numpy", "scipy", "pillow", "matplotlib", "rasterio", "pystac-client", "xarray", "zarr", "icechunk")},
            "notes": P.notes}
