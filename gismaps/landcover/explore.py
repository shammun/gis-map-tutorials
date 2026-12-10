"""gismaps.landcover.explore: land cover and land use of any place, for one year or through the years.

    from gismaps.landcover import explore as LC
    LC.make(preset="bangladesh")                                           # one year (the newest), a poster
    LC.make(preset="dhaka")                                                # change 2017 -> newest: slider film, slider poster,
                                                                           # side by side with a Sankey, small multiples
    LC.make(country="Brazil", region="Rondônia", source="modis", years="2001-latest/4", kind="change", theme="classic_dark")
    LC.make(lat=33.45, lon=-112.07, radius_km=40, source="esri", years="2017,latest", kind="change")

    python -m gismaps.landcover map --preset bangladesh --outputs poster
    python -m gismaps.landcover change --preset dhaka --outputs slider,slider_poster,pair,multiples,page

``kind="map"``     one year: the map in eight common classes and the area of each class
``kind="change"``  two or more years: what became what, where, and how much (km² and per cent)

Outputs: ``poster`` (one year), ``slider`` (the swipe film + GIF), ``slider_poster``, ``pair`` (first and last year
and the change map side by side with a from -> to panel), ``multiples`` (one small map per year + chart), ``page``
(an interactive before/after slider web page), and always a JSON record.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np

from .. import compare as C
from .. import credit as CR
from . import classes as K
from . import sources as SRC

OUTPUTS_MAP = ("poster", "page")
OUTPUTS_CHANGE = ("slider", "slider_poster", "pair", "multiples", "timelapse", "page")
CHARTS = ("sankey", "bars")

PRESETS = {
    "bangladesh": dict(
        kind="map", country="Bangladesh", source="esri", years="latest", recorded="2025", theme="paper_atlas", label="Bangladesh",
        title="Bangladesh: what covers the land",
        story="Bangladesh is mostly the delta of the Ganges, the Brahmaputra and the Meghna: flat farmland, the rivers and their "
              "char islands, the forested hills of the south-east and the Sundarbans mangroves in the south-west.",
        # Bangladesh's highest hills are about 1,000 m and in the tropics: a "Snow and ice" cell is a misclassification
        tiny_note={"Snow and ice": "Bangladesh has no snow or ice: a misclassification in the source map"},
        facts=[]),
    "dhaka": dict(
        kind="change", country="Bangladesh", box=(90.25, 23.62, 90.62, 23.98), source="esri", years="2017-latest", recorded="2017-2025", focus="Built-up",
        theme="nordic_light", label="Dhaka, Bangladesh", title="Dhaka spreads over its fields and wetlands",
        story="Dhaka keeps spreading. The maps show new streets and buildings year by year on what were rice fields, low-lying "
              "wetlands and floodplain round the city; the numbers are what the product counts, cell by cell.",
        facts=[]),
    "phoenix": dict(
        kind="change", country="United States", box=(-112.75, 33.20, -111.55, 33.90), source="esri", years="2017-latest", recorded="2017-2025", focus="Built-up",
        theme="sand_terracotta", label="Phoenix, Arizona", title="Phoenix grows into the desert",
        story="The Phoenix metropolitan area in the Sonoran Desert keeps adding new housing at its edges, on former farmland and "
              "desert scrub; the maps show where, year by year.",
        facts=[]),
    "mato_grosso": dict(
        kind="change", country="Brazil", box=(-56.80, -13.40, -54.80, -11.40), source="modis", years="2001-latest/3", recorded="2001-2025/3", focus="Crops",
        theme="classic_dark", label="Sorriso and Sinop, Mato Grosso", title="Mato Grosso: savanna and forest become cropland",
        story="Along the BR-163 highway in central Mato Grosso, around Sorriso, Lucas do Rio Verde and Sinop, the Cerrado savanna "
              "and the southern edge of the Amazon forest were turned into large soybean and maize farms.",
        facts=[]),
}

#: other looks of each preset (besides its own): every one is a full poster in the gallery
VARIANTS = {"bangladesh": ("nordic_light", "pastel_morning", "classic_dark", "ocean_deep", "risograph"),
            "dhaka": ("paper_atlas", "sand_terracotta", "classic_dark", "night_satellite", "blueprint"),
            "phoenix": ("nordic_light", "paper_atlas", "night_satellite", "ocean_deep", "mono_newspaper"),
            "mato_grosso": ("paper_atlas", "nordic_light", "ocean_deep", "night_satellite", "tropical")}


# ------------------------------------------------------------------------------------------------------------- helpers
def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in C.plain(text)).strip("_")[:48] or "place"


def parse_outputs(outputs, kind: str) -> tuple:
    allowed = OUTPUTS_MAP if kind == "map" else OUTPUTS_CHANGE
    if isinstance(outputs, str):
        outputs = [o.strip().lower() for o in outputs.replace("+", ",").split(",") if o.strip()]
    alias = {"video": "slider", "film": "slider", "mp4": "slider", "gif": "slider", "side_by_side": "pair", "static": "pair", "small_multiples": "multiples",
             "html": "page", "interactive": "page", "slider-poster": "slider_poster"}
    out = tuple(dict.fromkeys(alias.get(o, o) for o in outputs))
    bad = [o for o in out if o not in allowed]
    if bad or not out:
        raise ValueError(f"outputs for kind={kind!r} must be any of {', '.join(allowed)} (got {outputs!r})")
    return out


def class_index(name) -> int | None:
    if name in (None, "", "auto"):
        return None
    if isinstance(name, int):
        return name
    p = C.plain(name).replace("-", " ").replace("_", " ")
    for i, (a, b) in enumerate(zip(K.NAMES, K.SHORT)):
        if p in (C.plain(a).replace("-", " "), C.plain(b).replace("-", " ").replace("/", " ")) or C.plain(a).startswith(p):
            return i
    raise ValueError(f"focus must be one of {', '.join(K.NAMES)} (got {name!r})")


def _years_txt(ys) -> str:
    return f"{ys[0]}" if len(ys) == 1 else f"{ys[0]}–{ys[-1]}"


# ------------------------------------------------------------------------------------------------------------- panels
def class_bars(fr, rect, km2, title=None, size=18, most=8, total=None):
    """Bars of the area of each class, in the class colours, with km² and the share of the map."""
    from matplotlib.patches import Rectangle

    th = fr.theme
    x, y, w, h = rect
    if title:
        fr.fit_text(x, y + 18, title, size + 1, w, role="bold", colour=th.muted)
        y, h = y + 32, h - 32
    tot = total or float(np.sum(km2)) or 1.0
    idx = [i for i in np.argsort(-np.asarray(km2)) if km2[i] > 0][:most]
    if not idx:
        return
    step = min(40, h / len(idx))
    vmax = max(km2[i] for i in idx)
    for k, i in enumerate(idx):
        yy = y + k * step
        fr.fit_text(x, yy + step * 0.45, K.NAMES[i], size - 1, w * 0.36, colour=th.ink)
        bw = (w * 0.38) * km2[i] / vmax
        fr.ax.add_patch(Rectangle((x + w * 0.37, yy + step * 0.18), max(1.5, bw), step * 0.42, fc=K.COLOURS[i], ec=th.muted if th.mood == "light" else "none",
                                  lw=0.4, zorder=20))
        fr.fit_text(x + w, yy + step * 0.45, f"{C.fmt_km2(km2[i])} · {100 * km2[i] / tot:.1f} %", size - 2, w * 0.25, role="num", colour=th.muted, ha="right")


def _panel_factory(R: dict, kind: str):
    """The function that draws the right-hand column / lower block for the pages of one result."""
    ys, A, f = R["years"], R["areas"], R["focus"]
    src = SRC.SOURCES[R["source"]]

    def big(fr, rect, a, b):
        th = fr.theme
        bx, by, bw, bh = rect
        if kind == "map" or a == b:
            fr.fit_text(bx, by + 88, str(ys[b]), 96, bw, role="num", colour=th.accent)
            fr.fit_text(bx + 2, by + 124, f"{src['title']}", 20, bw, colour=th.muted)
            fr.fit_text(bx + 2, by + 150, f"map grid {R['cell_m']:g} m · {C.fmt_km2(R['total_km2'])} mapped", 19, bw, colour=th.muted)
            return
        d = A[b][f] - A[a][f]
        pct = (d / A[a][f] * 100) if A[a][f] > 0 else None
        sign = "+" if d >= 0 else "−"
        fr.fit_text(bx, by + 88, f"{sign}{C.fmt_km2(abs(d))}", 92, bw, role="num", colour=K.COLOURS[f] if th.mood == "dark" else th.accent)
        fr.fit_text(bx + 2, by + 124, f"{K.NAMES[f].lower()}, {ys[a]} to {ys[b]}" + (f"  ({sign}{abs(pct):.0f} %)" if pct is not None else ""), 22, bw,
                    colour=th.ink)
        fr.fit_text(bx + 2, by + 150, f"{src['title']} · grid {R['cell_m']:g} m", 18, bw, colour=th.muted)

    def keyrows():
        present = [i for i in range(K.N) if max(A[k][i] for k in range(len(ys))) > 0 and i not in R.get("hidden", ())]
        return [(K.COLOURS[i], K.NAMES[i]) for i in present]

    def draw(fr, info):
        r = info["rects"]
        a, b = info["left"], info["right"]
        if kind == "map":
            big(fr, r["big"], 0, 0)
            class_bars(fr, r["chart"], [0.0 if i in R.get("hidden", ()) else v for i, v in enumerate(A[0])], title=f"AREA OF EACH CLASS, {ys[0]}",
                       total=float(np.sum(A[0])))
            C.key(fr, r["key"], keyrows(), cols=2, size=17, gap=26)
            if r.get("thumbs"):
                fr.note(R["notes"][:2], x=r["thumbs"][0], y=r["thumbs"][1] + 24, size=17, width=r["thumbs"][2])
            return
        k = info["kind"]
        if k in ("film", "slider"):
            left_y, right_y = ys[a], ys[b]                  # the pictures as they stand on the map (the new year may be on the left)
            a, b = min(a, b), max(a, b)
            big(fr, r["big"], 0 if k == "slider" else a, b)
            C.series_chart(fr, r["chart"], ys, np.asarray(A), K.SHORT, K.COLOURS, now=ys[b], title="AREA OF EACH CLASS THROUGH THE YEARS (km²)", most=5)
            C.key(fr, r["key"], keyrows(), cols=2, size=17, gap=26)
            if r.get("thumbs"):
                fr.note([f"Left of the line: {left_y}. Right of the line: {right_y}.", R["notes"][0]], x=r["thumbs"][0], y=r["thumbs"][1] + 24, size=17,
                        width=r["thumbs"][2])
        elif k == "pair":
            big(fr, r["big"], 0, len(ys) - 1)
            cx, cy, cw, ch = r["chart"]
            if fr.orientation == "landscape":
                C.sankey(fr, (cx, cy, cw * 0.52, ch), R["matrix"], K.SHORT, K.COLOURS, left=str(ys[0]), right=str(ys[-1]), title="WHAT BECAME WHAT (km²)", size=16)
                C.from_to_bars(fr, (cx + cw * 0.56, cy, cw * 0.44, ch), A[0], A[-1], K.SHORT, K.COLOURS, left=str(ys[0]), right=str(ys[-1]),
                               title="AREA BEFORE AND AFTER", size=16, most=5)
            else:
                C.sankey(fr, (cx, cy, cw, ch), R["matrix"], K.SHORT, K.COLOURS, left=str(ys[0]), right=str(ys[-1]), title="WHAT BECAME WHAT (km²)", size=16)
            C.key(fr, r["key"], keyrows() + [("#e9e9e9", "Same class in both years (pale)")], cols=2 if fr.orientation == "landscape" else 1, size=16, gap=24,
                  title="THE THIRD MAP: CELLS THAT CHANGED, IN THEIR NEW CLASS")
        elif k == "timelapse":                                  # one year after the other: year label, counter, chart drawing itself
            j, t = info["year_index"], info["t"]
            th = fr.theme
            bx, by, bw, bh = r["big"]
            fr.fit_text(bx, by + 92, str(ys[j]), 104, bw * 0.48, role="num", colour=th.accent)
            v = A[j][f]                       # label, counter and chart switch together, on the first frame of the year
            fr.fit_text(bx + bw * 0.5, by + 64, C.fmt_km2(v), 46, bw * 0.5, role="num", colour=K.COLOURS[f] if th.mood == "dark" else th.ink)
            fr.fit_text(bx + bw * 0.5, by + 96, f"{K.NAMES[f].lower()} in {ys[j]}", 20, bw * 0.5, colour=th.muted)
            d = v - A[0][f]
            fr.fit_text(bx + bw * 0.5, by + 124, f"{'+' if d >= 0 else '−'}{C.fmt_km2(abs(d))} since {ys[0]}", 19, bw * 0.5, colour=th.muted)
            fr.fit_text(bx + 2, by + 150, f"{src['title']} · grid {R['cell_m']:g} m", 17, bw, colour=th.muted)
            C.series_chart(fr, r["chart"], ys[: j + 1] if j > 0 else [ys[0] - 0.25, ys[0] + 0.25], np.asarray(A[: j + 1] if j > 0 else [A[0], A[0]]), K.SHORT, K.COLOURS,
                           title="SHARE OF THE MAP (%), YEAR BY YEAR", kind="stack", xspan=ys)
            C.key(fr, r["key"], keyrows(), cols=2, size=17, gap=26)
            if r.get("thumbs"):
                fr.note([f"Each year in turn. Yellow flash: newly {K.NAMES[f].lower()} that year (cells that became {K.NAMES[f].lower()} and stayed so the next year).",
                         R["notes"][0]],
                        x=r["thumbs"][0], y=r["thumbs"][1] + 24, size=17, width=r["thumbs"][2])
        else:                                                   # multiples
            big(fr, r["big"], 0, len(ys) - 1)
            C.series_chart(fr, r["chart"], ys, np.asarray(A), K.SHORT, K.COLOURS, title="SHARE OF THE MAP (%)", kind="stack")
            C.key(fr, r["key"], keyrows(), cols=2, size=17, gap=26)

    return draw


# ------------------------------------------------------------------------------------------------------------- build
def gather(where: dict, source="esri", years="latest", route="auto", project=None, fast=True, cell_m=None, cache=None, log=print) -> dict:
    """Read every year onto one grid and count: dict(grid, years, classes [per year], areas [per year, km² per class],
    matrix (first -> last, km²), inside (outline mask), route, cell_m, total_km2)."""
    route = SRC.pick_route(source, route, project, log)
    ys = SRC.resolve_years(source, where["box"], years, route, project, log)
    g = C.grid(where["box"], cell_m=cell_m or _nice_cell(SRC.suggest_cell(source, where["box"], fast)))
    log(f"grid: {g['shape'][1]} x {g['shape'][0]} cells of {g['cell_m']:g} m; years {', '.join(map(str, ys))}; route {route}")
    inside = C.outline_mask(g, where.get("shape"))
    cls, A, kept, dropped = [], [], [], []
    for y in ys:
        r = SRC.read(source, y, g, route, project, cache, log)
        share = float(np.isfinite(r["codes"][inside]).mean()) if inside.any() else 0.0
        if share < 0.5:                                       # an empty or unfinished year of the archive: said, and left out
            log(f"  {y}: the product has data for only {100 * share:.0f} % of this place (the year is not complete yet): left out")
            dropped.append(y)
            continue
        c = np.where(inside, r["classes"], -1).astype("int16")
        cls.append(c)
        A.append(C.areas(c, K.N, g))
        kept.append(y)
    if dropped and dropped[-1] == ys[-1]:                       # the newest year was empty: the newest complete one takes its place
        have = SRC.years(source, where["box"], route, project, log)
        for y in sorted((v for v in have if v < ys[-1] and v not in kept), reverse=True)[:3]:
            r = SRC.read(source, y, g, route, project, cache, log)
            if inside.any() and float(np.isfinite(r["codes"][inside]).mean()) >= 0.5:
                c = np.where(inside, r["classes"], -1).astype("int16")
                cls.append(c)
                A.append(C.areas(c, K.N, g))
                kept.append(y)
                log(f"  the newest complete year here is {y}")
                break
    if not kept:
        raise RuntimeError(f"{SRC.SOURCES[source]['title']} has no complete map of this place for {ys}")
    ys = kept
    M = C.transitions(cls[0], cls[-1], K.N, g)
    return dict(grid=g, years=ys, dropped_years=dropped, classes=cls, areas=[a.tolist() for a in A], matrix=M, inside=inside, route=route, source=source, cell_m=g["cell_m"],
                total_km2=float(C.areas(np.where(inside, 0, -1), 1, g)[0]))


def _nice_cell(c: float) -> float:
    for s in (10, 20, 30, 40, 50, 60, 80, 100, 120, 150, 200, 250, 300, 400, 500, 750, 1000, 1500, 2000):
        if s >= c:
            return float(s)
    return float(round(c, -3))


def _command(p: dict) -> str:
    c = [f"python -m gismaps.landcover {p['kind']}"]
    if p.get("preset"):
        c.append(f"--preset {p['preset']}")
    else:
        if p.get("lat") is not None:
            c.append(f"--lat {p['lat']:g} --lon {p['lon']:g} --radius-km {p['radius_km']:g}")
        elif p.get("region"):
            c.append(f'--country "{p["country"]}" --region "{p["region"]}"')
        elif p.get("box"):
            c.append("--box " + ",".join(f"{v:g}" for v in p["box"]))
        elif p.get("country"):
            c.append(f'--country "{p["country"]}"')
    P = PRESETS.get(p.get("preset") or "", {})
    for k in ("source", "years", "focus", "theme", "background", "palette", "orientation", "divider", "route"):
        v = p.get(k)
        dflt = P.get(k, {"source": "esri", "years": "latest" if p["kind"] == "map" else "2017-latest", "theme": "classic_dark", "orientation": "landscape",
                          "divider": "vertical", "route": "auto"}.get(k))
        if v not in (None, "") and v != dflt:
            c.append(f'--{k} "{v}"' if " " in str(v) else f"--{k} {v}")
    c.append("--outputs " + ",".join(p["outputs"]))
    if not p.get("fast", True):
        c.append("--full")
    if p.get("author") is None:
        c.append("--no-author")
    elif p["author"] != CR.AUTHOR:
        c.append(f'--author "{p["author"]}"')
    if p.get("name"):
        c.append(f"--name {p['name']}")
    return " ".join(c)


def cli(**choices) -> str:
    """The command line of a set of ``make`` choices (for the notebooks and the web page)."""
    p = dict(choices)
    p.setdefault("kind", PRESETS.get(p.get("preset") or "", {}).get("kind", "map"))
    outs = p.get("outputs") or (("poster", "page") if p["kind"] == "map" else ("slider", "slider_poster", "pair", "multiples", "page"))
    p["outputs"] = parse_outputs(outs, p["kind"])
    p.setdefault("author", CR.AUTHOR)
    return _command(p)


def code(**choices) -> str:
    """The Python lines that make the same map (for the notebooks and the web page)."""
    args = ", ".join(f"{k}={v!r}" for k, v in choices.items() if v not in (None, ""))
    return f"from gismaps.landcover import explore\nmade = explore.make({args})"


def make(preset=None, kind=None, country=None, region=None, lat=None, lon=None, radius_km=None, box=None, source=None, years=None, focus=None,
         theme=None, background=None, palette=None, orientation="landscape", divider="vertical", outputs=None, fast=True, route="auto", project=None,
         cell_m=None, title=None, author=CR.AUTHOR, out_dir="out", name=None, cache=None, film_seconds=None, view=None, log=print) -> dict:
    """Make the land-cover map (``kind="map"``) or the change pictures (``kind="change"``) of a place.

    Parameters
    ----------
    preset : one of ``PRESETS`` (its choices fill every argument left as None)
    kind : "map" (one year) or "change" (two or more years)
    country, region, lat, lon, radius_km, box : where (see ``gismaps.compare.locate``)
    source : "esri" (default), "worldcover", "dynamicworld", "modis", "cci"
    years : "latest" (map default), "2017-latest" (change default), "2001-latest/3" (every third year), "2017,2020,latest", 2021 ...
    focus : the class whose change is the big number ("Built-up", "Crops", "Trees" ...; None = the class that changed most)
    theme, background, palette : the look (``gismaps.look.themes``)
    orientation : "landscape" or "portrait"; divider : "vertical" or "diagonal" (the slider line)
    outputs : map: poster, page; change: slider, slider_poster, pair, multiples, page
    fast : quick half-size pictures (True) or full size (False: 3840 x 2160 posters, 1920 x 1080 film at 30 fps)
    route : "auto", "gee" or "stac" (see ``gismaps.landcover.sources``); project : Earth Engine cloud project
    author : the name in "Map created by ..." (None = no line)

    Returns
    -------
    dict with the paths made (poster, video, gif, slider_poster, pair, multiples, page, json) and ``numbers``.
    """
    P = dict(PRESETS[preset]) if preset else {}
    if preset and preset not in PRESETS:
        raise ValueError(f"preset must be one of {', '.join(PRESETS)} (got {preset!r})")
    kind = kind or P.get("kind") or ("change" if years and any(ch in str(years) for ch in "-,") else "map")
    if kind not in ("map", "change"):
        raise ValueError(f"kind must be \"map\" or \"change\" (got {kind!r})")
    point = lat is not None and lon is not None
    if preset and not (point or box is not None or country):
        country, region, box = P.get("country"), P.get("region"), P.get("box")
    source = source or P.get("source", "esri")
    years = years if years not in (None, "") else P.get("years", "latest" if kind == "map" else "2017-latest")
    theme = theme or P.get("theme", "classic_dark")
    focus = focus if focus not in (None, "") else P.get("focus")
    if view not in (None, "", "slider", "timelapse"):
        raise ValueError(f"view must be \"slider\" or \"timelapse\" (got {view!r})")
    if view == "timelapse" and not outputs:
        outputs = ("timelapse",)
    outputs = parse_outputs(outputs or (("poster", "page") if kind == "map" else ("slider", "slider_poster", "pair", "multiples", "page")), kind)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    where = C.locate(country=country if not (box is not None and not region) or point else None, region=region, lat=lat, lon=lon, radius_km=radius_km,
                     box=box, cache=cache)
    if box is not None and not point and country:                # a preset box keeps its country for names and district lines
        hit = C.places.B.country_code(country)
        if hit:
            where["isos"], where["country"] = [hit[0]], hit[1]
    if P and not point:
        where["label"] = P.get("label", where["label"])
    R = gather(where, source, years, route, project, fast, cell_m, cache, log)
    ys = R["years"]
    if kind == "change" and len(ys) < 2:
        raise ValueError(f"a change needs two years or more; the product has only {ys} for this choice of years={years!r}")
    if kind == "map":
        ys = R["years"] = ys[-1:]
        R["classes"], R["areas"] = R["classes"][-1:], R["areas"][-1:]
    A = np.asarray(R["areas"])
    fi = class_index(focus)
    if fi is None:
        fi = int(np.argmax(np.abs(A[-1] - A[0]))) if kind == "change" else int(np.argmax(A[-1]))
    R["focus"] = fi
    src = SRC.SOURCES[source]
    credits = [SRC.credit(source, ys, R["route"])]
    R["notes"] = [f"Eight common classes made from the {src['title']} classes (gismaps.landcover.classes).",
                  "Areas are counted on the map grid; each map shows one product: products differ, so compare years of the same product."]
    # classes too small to read (fewer than 3 map cells and under 0.01 % of the map in every year) stay out of the key
    # and the bars, and a note names them with their area (Bangladesh 2025: "Snow and ice" 0.56 km², one 750 m cell)
    cell_km2 = (float(R["cell_m"]) / 1000.0) ** 2
    thr = max(3 * cell_km2, 1e-4 * float(R["total_km2"]))
    R["hidden"] = [i for i in range(K.N) if 0 < A[:, i].max() < thr]
    if R["hidden"]:
        why = P.get("tiny_note", {}) if P else {}
        parts = [f"{K.NAMES[i]} {C.fmt_km2(A[:, i].max())} ({max(1, round(A[:, i].max() / cell_km2))} map cell"
                 f"{'s' if round(A[:, i].max() / cell_km2) > 1 else ''}{'; ' + why[K.NAMES[i]] if K.NAMES[i] in why else ''})" for i in R["hidden"]]
        R["notes"].insert(0, "Too small to show in the key and bars: " + "; ".join(parts) + ".")
    place = where["label"]
    if kind == "map":
        ttl = title or P.get("title") or f"{place}: land cover {ys[-1]}"
        sub = f"{src['title']}, {ys[-1]}, in eight common classes. Map grid {R['cell_m']:g} m."
    else:
        ttl = title or P.get("title") or f"{place}: land cover {ys[0]} to {ys[-1]}"
        sub = (f"{src['title']}, {_years_txt(ys)} ({len(ys)} maps), eight common classes, grid {R['cell_m']:g} m. "
               f"{K.NAMES[fi]}: {C.fmt_km2(A[0][fi])} in {ys[0]}, {C.fmt_km2(A[-1][fi])} in {ys[-1]}.")
    stem = name or (f"landcover_{preset}" if preset else f"landcover_{kind}_{_slug(place)}")
    if theme != P.get("theme", "classic_dark") and not name:
        stem += f"_{theme}"
    poster_scale, film_scale = (0.5, 0.5) if fast else (2.0, 1.0)
    common = dict(theme=theme, background=background, palette=palette, orientation=orientation, title=ttl, subtitle=sub, credits=credits, author=author,
                  cache=cache, log=log, kicker="Land cover" if kind == "map" else "Land cover change")
    st = C.Stage(where, R["grid"], scale=poster_scale, **common)
    pics = [K.picture(c) for c in R["classes"]]
    outside = ~R["inside"]
    if outside.any():                                          # beyond the counted outline: quiet land and sea, not "no data"
        gp = C.ground_picture(R["grid"], st.th)
        for p in pics:
            p[outside] = gp[outside]
    layers = [C.Layer(p, str(y)) for p, y in zip(pics, ys)]
    panel = _panel_factory(R, kind)
    made = {}
    if kind == "map":
        if "poster" in outputs:
            made["poster"] = C.single(st, layers[-1], out / f"{stem}.png", panel=panel, chip_text=True)
    else:
        if "slider" in outputs:
            stf = C.Stage(where, R["grid"], scale=film_scale, geo=st.geo, **common)
            res = C.slider_film(stf, layers, out / f"{stem}_slider.mp4", panel=panel, divider=divider, gif=out / f"{stem}_slider.gif", seconds=film_seconds, log=log)
            made["video"], made["gif"] = res["video"], res.get("gif")
            R["film_seconds"] = res["seconds"]
        if "slider_poster" in outputs:
            made["slider_poster"] = C.slider_poster(st, layers[0], layers[-1], out / f"{stem}_slider_poster.png", panel=panel, divider=divider, layers=layers)
        if "pair" in outputs:
            cp = K.change_picture(R["classes"][0], R["classes"][-1], ground="#f4f4f4" if st.th.mood == "light" else "#d8d8d8")
            if outside.any():
                cp[outside] = gp[outside]
            chg = C.Layer(cp, f"Changed {ys[0]} to {ys[-1]}")
            made["pair"] = C.side_by_side(st, [layers[0], layers[-1], chg], out / f"{stem}_pair.png", panel=panel)
        if "timelapse" in outputs:
            stf = C.Stage(where, R["grid"], scale=film_scale, geo=st.geo, names=st.names_in, **common)
            cl = R["classes"]                 # flash only what became the focus class and stayed so (yearly classes flicker)
            changed = [None] + [(cl[k] == fi) & (cl[k - 1] != fi) & (cl[k - 1] >= 0) & ((cl[k + 1] == fi) if k + 1 < len(cl) else True)
                                for k in range(1, len(ys))]
            res = C.timelapse_film(stf, layers, out / f"{stem}_timelapse.mp4", changed=changed, panel=panel, gif=out / f"{stem}_timelapse.gif",
                                   seconds=film_seconds, log=log)
            made["timelapse"], made["timelapse_gif"] = res["video"], res.get("gif")
            R["timelapse_seconds"] = res["seconds"]
        if "multiples" in outputs:
            made["multiples"] = C.small_multiples(st, layers, out / f"{stem}_multiples.png", panel=panel)
    if "page" in outputs:
        made["page"] = write_page(out / f"{stem}.html", pics, ys, ttl, sub, credits, author, st.th, kind)
    # the record
    params = dict(preset=preset, kind=kind, country=country, region=region, lat=lat, lon=lon, radius_km=radius_km, box=list(box) if box is not None else None,
                  source=source, years=years, focus=K.NAMES[fi], theme=theme, background=background, palette=palette, orientation=orientation, divider=divider,
                  outputs=list(outputs), fast=fast, route=route, author=author, name=name)
    M = R["matrix"]
    nums = dict(years=ys, source=source, product=src["title"], route=R["route"], data_versions=f"{src['title']} {', '.join(map(str, ys))} (newest year asked at run time: {ys[-1]})",
                years_left_out=R.get("dropped_years", []), cell_m=R["cell_m"], grid_shape=list(R["grid"]["shape"]), mapped_km2=round(R["total_km2"], 2), focus=K.NAMES[fi],
                hidden_classes=[K.NAMES[i] for i in R.get("hidden", [])], hidden_note=R["notes"][0] if R.get("hidden") else None,
                areas_km2={str(y): {K.NAMES[i]: round(float(a[i]), 3) for i in range(K.N)} for y, a in zip(ys, R["areas"])},
                focus_change_km2=round(float(A[-1][fi] - A[0][fi]), 3) if kind == "change" else None,
                transitions_km2={K.NAMES[i]: {K.NAMES[j]: round(float(M[i, j]), 3) for j in range(K.N) if M[i, j] > 0} for i in range(K.N) if M[i].sum() > 0}
                if kind == "change" else None,
                changed_km2=round(float(M.sum() - np.trace(M)), 3) if kind == "change" else None)
    rec = dict(explorer="landcover", made=dt.datetime.now().isoformat(timespec="seconds"), command=_command(dict(params, outputs=outputs)),
               code=code(**{k: v for k, v in params.items() if k in ("preset", "kind", "country", "region", "lat", "lon", "radius_km", "box", "source", "years", "focus",
                                                                       "theme", "outputs", "fast")}),
               place=dict(label=place, box=[round(v, 5) for v in where["box"]], kind=where["kind"], isos=where.get("isos")), parameters=params, numbers=nums,
               title=ttl, subtitle=sub, story=P.get("story"), facts=P.get("facts", []), credits=credits + st.geo["credits"], author_line=CR.author_line(author),
               sources=[dict(name=src["title"], url=src["url"], licence=src["licence"])],
               files={k: Path(v).name for k, v in made.items() if v})
    (out / f"{stem}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    made["json"] = out / f"{stem}.json"
    made["numbers"] = nums
    log(f"made: {', '.join(k for k in made if k not in ('numbers',))}")
    return made


def write_page(path, pics, years, title, subtitle, credits, author, th, kind) -> Path:
    """A small web page: the first and the last map under a slider you drag (or one map for kind="map"), with
    the years, the legend and the credits. The pictures are written next to it as PNG."""
    from PIL import Image

    path = Path(path)
    stem = path.stem
    names = []
    for k in ([0, len(pics) - 1] if kind == "change" else [len(pics) - 1]):
        im = Image.fromarray((np.clip(pics[k], 0, 1) * 255).astype("uint8"))
        if im.width < 1400:
            im = im.resize((min(1600, im.width * 2), int(min(1600, im.width * 2) * im.height / im.width)), Image.NEAREST)
        fn = f"{stem}_{years[k]}.png"
        im.save(path.parent / fn, optimize=True)
        names.append(fn)
    legend = "".join(f'<span class="k"><i style="background:{c}"></i>{n}</span>' for c, n in zip(K.COLOURS, K.NAMES))
    who = CR.author_line(author) or ""
    bg, ink, muted, acc = th.bg, th.ink, th.muted, th.accent
    if kind == "change":
        body = f"""<div class="sw" id="sw"><img src="{names[1]}" alt="{years[-1]}"><div class="b" id="b"><img src="{names[0]}" alt="{years[0]}"></div>
<div class="l" id="l"></div><span class="t tl">{years[0]}</span><span class="t tr">{years[-1]}</span></div>
<input type="range" id="r" min="0" max="100" value="50" aria-label="Move the line between {years[0]} and {years[-1]}">"""
        js = """<script>const r=document.getElementById('r'),b=document.getElementById('b'),l=document.getElementById('l'),s=document.getElementById('sw');
function u(){b.style.clipPath='inset(0 '+(100-r.value)+'% 0 0)';l.style.left=r.value+'%';}r.addEventListener('input',u);
s.addEventListener('pointermove',e=>{if(e.buttons){const q=s.getBoundingClientRect();r.value=Math.max(0,Math.min(100,(e.clientX-q.left)/q.width*100));u();}});
s.addEventListener('pointerdown',e=>{const q=s.getBoundingClientRect();r.value=Math.max(0,Math.min(100,(e.clientX-q.left)/q.width*100));u();});u();</script>"""
    else:
        body = f'<div class="sw"><img src="{names[0]}" alt="{years[-1]}"><span class="t tl">{years[-1]}</span></div>'
        js = ""
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
body{{margin:0;background:{bg};color:{ink};font:16px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}main{{max-width:1100px;margin:0 auto;padding:16px}}
h1{{font-size:clamp(20px,4vw,30px);margin:8px 0}}p{{color:{muted};margin:6px 0 12px}}.sw{{position:relative;touch-action:none;user-select:none;line-height:0}}
.sw img{{width:100%;display:block;image-rendering:pixelated}}.b{{position:absolute;inset:0}}.l{{position:absolute;top:0;bottom:0;width:3px;margin-left:-1.5px;background:{acc}}}
.t{{position:absolute;top:10px;background:{ink};color:{bg};font:600 15px system-ui;padding:6px 10px;border-radius:7px;line-height:1.2}}.tl{{left:10px}}.tr{{right:10px}}
input[type=range]{{width:100%;height:44px;accent-color:{acc}}}.k{{display:inline-flex;align-items:center;gap:6px;margin:4px 12px 4px 0;font-size:14px}}
.k i{{width:16px;height:16px;border-radius:3px;display:inline-block;border:1px solid {muted}}}small{{display:block;color:{muted};margin-top:12px;font-size:13px}}
</style></head><body><main><h1>{title}</h1><p>{subtitle}</p>{body}<div>{legend}</div>
<small>{who}{' · ' if who else ''}{' · '.join(credits)}</small></main>{js}</body></html>"""
    path.write_text(html, encoding="utf-8")
    return path
