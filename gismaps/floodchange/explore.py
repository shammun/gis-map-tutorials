"""gismaps.floodchange.explore: a flood before and after, from Sentinel-1 radar or Sentinel-2 pictures.

    from gismaps.floodchange import explore as FC
    FC.make(preset="sylhet_2022")                       # radar: slider film, slider poster, side by side, web page
    FC.make(preset="derna_2023")                        # Sentinel-2: true colour before and after, water index
    FC.make(country="Spain", region="Valencia", method="s2", before="2024-10-10:2024-10-27", after="2024-10-30:2024-11-10")
    FC.make(event="gdacs:FL:1102498", method="s1")      # an event of the flood catalogue (gismaps.sar.catalogue)

    python -m gismaps.floodchange --preset sylhet_2022 --outputs slider,slider_poster,pair,page
    python -m gismaps.floodchange --lat 39.40 --lon -0.40 --radius-km 15 --method s2 --before 2024-10-10:2024-10-27 --after 2024-10-30:2024-11-10

Two methods, one set of pictures:

``method="s1"``  Sentinel-1 radar (sees through cloud). The change-detection recipe of ``gismaps.sar.flooding``
                 (UN-SPIDER recommended practice): same-track pictures before and after, Lee speckle filter, open
                 water darker than a split-based Otsu threshold AND at least 3 dB darker than before, permanent water
                 (JRC Global Surface Water), slopes over 5° and ground more than 20 m above the nearest permanent water
                 (Copernicus DEM) masked, small patches dropped. This module reuses that code unchanged.
``method="s2"``  Sentinel-2 Level-2A (``gismaps.floodchange.s2``): the clearest date of each window, scene-classification
                 cloud mask, MNDWI (Xu 2006) or NDWI (McFeeters 1996) above 0, the same permanent-water mask and
                 minimum patch size; true colour or false colour (SWIR) for the pictures.

Outputs (``outputs=``): ``slider`` (swipe film + GIF: before on the left of the line, after on the right, the new
water in orange), ``slider_poster`` (the line in the middle), ``pair`` (before | after | flood extent side by side,
flooded km² per district), ``page`` (an interactive before/after page), and always a JSON record.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np

from .. import compare as C
from .. import credit as CR
from ..look import themes as T

OUTPUTS = ("slider", "slider_poster", "pair", "page")
VIEWS = ("true", "false")
GSW_CREDIT = "Permanent water: JRC Global Surface Water, source EC JRC/Google (Pekel et al. 2016)"


def _sar_presets():
    from ..sar import floods as SF

    return SF.PRESETS


PRESETS = {
    "sylhet_2022": dict(method="s1", base="sylhet_2022", theme="classic_dark", view="true"),
    "sindh_2022": dict(method="s1", base="sindh_2022", theme="paper_atlas", view="true"),
    "feni_2024": dict(method="s1", base="feni_2024", theme="nordic_light", view="true"),
    "derna_2023": dict(
        method="s2", label="Derna, Libya, September 2023", box=(22.560, 32.700, 22.700, 32.790), country="Libya",
        before=("2023-08-20", "2023-09-09"), after=("2023-09-12", "2023-09-30"), theme="sand_terracotta", view="true", water_index="mndwi",
        algo=dict(target="mud", prefer="clear"),
        title="Derna, Libya: the wadi that swept through the city",
        story="Storm Daniel brought torrential rain to north-eastern Libya on 10 September 2023. Two dams on the Wadi Derna above the city "
              "burst and a flood wave swept through the city centre to the sea. The World Health Organization reported 4,014 people "
              "killed and more than 8,500 missing as of 22 September 2023.",
        facts=[dict(text="the burst of two dams caused the release of a devastating flood wave sweeping through the city centre",
                    source="UN OCHA, Libya Flood Response Flash Appeal (Sept-Dec 2023)",
                    url="https://reliefweb.int/report/libya/libya-flood-response-flash-appeal-sept-2023-dec-2023-issued-september-2023-enar"),
               dict(text="WHO reported 4,014 people killed and over 8,500 remaining missing (22 September 2023)",
                    source="WHO Regional Office for the Eastern Mediterranean, Libya floods", url="https://www.emro.who.int/lby/floods/index.html")],
        note="The flood wave ran through the city to the sea within hours, so the clear picture after it (22 September) shows little "
             "standing water. What it shows is the scar: along the wadi plants and buildings were swept away and the ground was left bare or under "
             "mud. The orange area is that scar (plants lost and barer ground on the picture after), not water."),
    "valencia_2024": dict(
        method="s2", label="L'Horta Sud and the Albufera, Valencia, 2024", box=(-0.520, 39.250, -0.250, 39.505), country="Spain",
        before=("2024-10-05", "2024-10-28"), after=("2024-10-30", "2024-11-12"), theme="nordic_light", view="true", water_index="mndwi",
        event_date="2024-10-29",           # the day of the flood (AEMET / Spanish government); the first clear picture after it is later
        title="Valencia, October 2024: the DANA floods south of the city",
        story="On 29 October 2024 a cut-off low (DANA) poured extreme rain on the province of Valencia. The Poyo ravine overflowed into "
              "Paiporta, Catarroja and the other towns of L'Horta Sud, and the water ran on into the Albufera lagoon. Spain's government "
              "reported 223 deaths by 8 November 2024.",
        facts=[dict(text="death toll from Spain's floods climbs to 223 (Spain's transport minister, 8 November 2024)",
                    source="Anadolu Agency, 8 November 2024", url="https://aa.com.tr/en/europe/death-toll-from-spains-floods-climbs-to-223/3388778")],
        note="The rice fields round the Albufera are often flooded on purpose in autumn and winter: water there is not all flood."),
}

#: other looks of each preset (besides its own): every one is a full poster in the gallery
VARIANTS = {"sylhet_2022": ("nordic_light", "paper_atlas", "ocean_deep", "night_satellite", "chalkboard"),
            "sindh_2022": ("sand_terracotta", "nordic_light", "classic_dark", "night_satellite", "risograph"),
            "feni_2024": ("paper_atlas", "pastel_morning", "classic_dark", "ocean_deep", "blueprint"),
            "derna_2023": ("paper_atlas", "nordic_light", "classic_dark", "ocean_deep", "mono_newspaper"),
            "valencia_2024": ("paper_atlas", "pastel_morning", "classic_dark", "ocean_deep", "risograph")}


def preset_choices(name: str) -> dict:
    if name not in PRESETS:
        raise ValueError(f"preset must be one of {', '.join(PRESETS)} (got {name!r})")
    P = dict(PRESETS[name])
    if P.get("base"):
        B = _sar_presets()[P["base"]]
        for k in ("label", "box", "country", "before", "after", "title", "story", "facts", "note"):
            if k in B and k not in P:
                P[k] = B[k]
    return P


def parse_outputs(outputs) -> tuple:
    if isinstance(outputs, str):
        outputs = [o.strip().lower() for o in outputs.replace("+", ",").split(",") if o.strip()]
    alias = {"video": "slider", "film": "slider", "mp4": "slider", "gif": "slider", "poster": "slider_poster", "side_by_side": "pair", "static": "pair",
             "html": "page"}
    out = tuple(dict.fromkeys(alias.get(o, o) for o in outputs))
    bad = [o for o in out if o not in OUTPUTS]
    if bad or not out:
        raise ValueError(f"outputs must be any of {', '.join(OUTPUTS)} (got {outputs!r})")
    return out


def colours(theme) -> dict:
    """The flood colours on a theme (as in the radar maps: new water orange, water before pale blue, permanent blue)."""
    from ..sar import sheet as SH

    return SH.colours(theme)


# ------------------------------------------------------------------------------------------------------------ methods
def run_s1(where, before, after, theme, fast=True, route="auto", project=None, cache=None, log=print, **kw) -> dict:
    """Sentinel-1: ``gismaps.sar.floods.prepare`` + ``analyse`` (unchanged), then the pictures of the slider."""
    from ..sar import floods as SF

    r = SF.pick_route(route, project, log)
    d = SF.prepare(where, before, after, fast=fast, route=r, project=project, cache=cache, log=log, max_dates=kw.get("max_dates", 4))
    an = SF.analyse(d, change_db=kw.get("change_db", -3.0), threshold_db=kw.get("threshold_db", "auto"), max_slope=kw.get("max_slope", 5.0),
                    max_height=kw.get("max_height", 20.0), min_cells=kw.get("min_cells", 8), log=log)
    pic = SF.Picture(d, an, T.get(theme))
    k = an["top"]
    run = an["runs"][k]
    c = pic.c
    before_pic = pic.water(pic.radar(None))
    after_plain = pic.water(pic.radar(k))
    after_flood = pic.flood(k, 1.0, "after")
    extent = pic.flood(k, 1.0, "before")
    for im in (after_flood, extent):
        C.hatch(im, ~run["seen"], T.mix(T.get(theme).ink, "#808080", 0.4))
    n = an["numbers"]
    D = C.districts(d["grid"], where.get("isos") or [])
    rows = C.by_district(run["flood"], d["grid"], D, an["inside"], run["seen"])
    n["districts"] = [dict(name=q["name"], km2=round(q["km2"], 3), share=round(q["share"], 4)) for q in rows[:12]]
    n["district_level"] = D["level"]
    years = sorted({d["before_dates"][0][:4], run["date"][:4]})
    credits = [f"Contains modified Copernicus Sentinel data {'–'.join(years)} (Sentinel-1 " + ("GRD, processed in Google Earth Engine)" if r == "gee" else "RTC, Microsoft Planetary Computer)"),
               GSW_CREDIT, "Heights: Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA"]
    return dict(what="new water", target="water", method="s1", grid=d["grid"], before_pic=before_pic, after_pic=after_flood, after_plain=after_plain, extent=extent,
                before_label=f"Before · {SF.nice_span(d['before_dates'][0], d['before_dates'][-1])}", after_label=f"After · {SF.nice_date(run['date'])}",
                after_date=run["date"], before_dates=d["before_dates"], flood=run["flood"], seen=run["seen"], km2=run["km2"], seen_km2=run["seen_km2"],
                rows=rows, district_level=D["level"], colours=c, credits=credits, steps=an["steps"], numbers=n, route=r,
                how=f"Sentinel-1 radar {d['pol']}, track {d['track']} ({d['orbit']}); change detection (dark after and ≥ 3 dB darker than before)",
                read="Grey ground that turned dark between the two radar pictures = new water (orange).", has_prior=True)


def run_s2(where, before, after, theme, fast=True, view="true", water_index="mndwi", threshold=0.0, min_cells=8, target="water", cache=None, log=print, **kw) -> dict:
    """Sentinel-2: clearest date of each window, cloud mask, water index, new water; the pictures of the slider."""
    from ..sar import flooding as F
    from ..sar import floods as SF
    from ..sar import s1 as S1
    from . import s2

    before, after = SF.parse_window(before, "before"), SF.parse_window(after, "after")
    if before[1] >= after[0]:
        raise ValueError(f"the before window ({before[0]} to {before[1]}) must end before the after window starts ({after[0]})")
    if view not in VIEWS:
        raise ValueError(f"view must be one of {', '.join(VIEWS)} (got {view!r})")
    if water_index not in ("mndwi", "ndwi"):
        raise ValueError(f"water_index must be \"mndwi\" or \"ndwi\" (got {water_index!r})")
    g = C.grid(where["box"], max_cells=1.2e6 if fast else 4.0e6, min_cell_m=10.0)
    log(f"grid: {g['shape'][1]} x {g['shape'][0]} cells of {g['cell_m']:g} m")
    db = s2.best_date(s2.search(g["box"], *before, log=log), g, "clear", cache, log)
    da = s2.best_date(s2.search(g["box"], *after, log=log), g, kw.get("prefer", "clear"), cache, log)
    log(f"before: {db['date']} ({100 * db['clear']:.0f} % clear); after: {da['date']} ({100 * da['clear']:.0f} % clear)")
    rb, ra = s2.read_date(db, g, cache=cache, log=log), s2.read_date(da, g, cache=cache, log=log)
    season = S1.surface_water(g, "seasonality", cache, log)
    permanent = np.nan_to_num(season, nan=0.0) >= 10
    if target not in ("water", "mud"):
        raise ValueError(f"target must be \"water\" (new standing water) or \"mud\" (ground scoured or buried) (got {target!r})")
    det = (s2.detect(rb, ra, permanent, water_index, float(threshold), int(min_cells)) if target == "water"
           else s2.detect_mud(rb, ra, permanent, kw.get("d_ndvi", -0.08), kw.get("d_bsi", 0.04), int(min_cells), water_index))
    bands = ("B04", "B03", "B02") if view == "true" else ("B12", "B08", "B04")
    look = s2.stretch([rb, ra], bands)
    c = colours(theme)
    bp, ap = look(rb), look(ra)
    C.paint(bp, permanent, c["permanent"], 0.55)
    af = ap.copy()
    C.paint(af, det["flood"], c["flood"], 0.62)
    ext = 0.45 * bp + 0.55 * np.array(T.rgb("#f2f2f2"))
    C.paint(ext, ~det["seen"], c["unseen"], 0.85)
    C.paint(ext, det["water_before"], c["prior"], 0.85)
    C.paint(ext, permanent, c["permanent"], 0.95)
    C.paint(ext, det["flood"], c["flood"], 0.95)
    nocol = T.mix(T.get(theme).ink, "#808080", 0.4)
    C.hatch(af, ~det["seen"], nocol)
    C.hatch(ext, ~det["seen"], nocol)
    inside = F.outline_mask(g, where.get("shape"))
    km2 = F.area_km2(det["flood"], g, inside)
    seen_km2 = F.area_km2(det["seen"], g, inside)
    D = C.districts(g, where.get("isos") or [])
    rows = C.by_district(det["flood"], g, D, inside, det["seen"])
    years = sorted({db["date"][:4], da["date"][:4]})
    idx = "MNDWI (green, SWIR1; Xu 2006)" if water_index == "mndwi" else "NDWI (green, NIR; McFeeters 1996)"
    steps = [f"Before: Sentinel-2 L2A of {SF.nice_date(db['date'])}, {100 * db['clear']:.0f} % of the map clear; after: {SF.nice_date(da['date'])}, {100 * da['clear']:.0f} % clear.",
             "Cloud mask: scene classification (SCL) classes 2, 4, 5, 6, 7 and 11 kept as clear.",
             f"Water: {idx} above {float(threshold):g} on each date.",
             ("Flood: water after that was not water before, not permanent water (JRC GSW, ≥ 10 months a year), seen clear on both dates; "
              if target == "water" else
              f"Scar: plants lost (NDVI down by more than {abs(kw.get('d_ndvi', -0.08)):g}) and barer ground (bare soil index, Rikimaru et al. 2002, up by more than "
              f"{kw.get('d_bsi', 0.04):g}), not water before nor permanent water; ") + f"patches of fewer than {min_cells} cells dropped."]
    nums = dict(date=da["date"], before_date=db["date"], flooded_km2=km2, seen_km2=seen_km2, clear_before=round(db["clear"], 3), clear_after=round(da["clear"], 3),
                water_index=water_index, threshold=float(threshold), cell_m=g["cell_m"], kept=det["kept"],
                districts=[dict(name=r["name"], km2=round(r["km2"], 3), share=round(r["share"], 4)) for r in rows[:12]], district_level=D["level"])
    credits = [s2.CREDIT.format(years="–".join(years)), GSW_CREDIT]
    return dict(what="new water" if target == "water" else "ground scoured or under mud", target=target, method="s2", grid=g, before_pic=bp, after_pic=af, after_plain=ap, extent=ext, before_label=f"Before · {SF.nice_date(db['date'])}",
                after_label=f"After · {SF.nice_date(da['date'])}", after_date=da["date"], before_dates=[db["date"]], flood=det["flood"], seen=det["seen"], km2=km2,
                seen_km2=seen_km2, rows=rows, district_level=D["level"], colours=c, credits=credits, steps=steps, numbers=nums, route="stac",
                how=f"Sentinel-2 L2A {'true colour' if view == 'true' else 'false colour (SWIR1, NIR, red)'}; " + (f"water by {idx}" if target == "water" else "scar by NDVI loss + bare soil index rise"),
                read=("Ground that turned to water between the two pictures (water index above 0 after, not before) = new water (orange)." if target == "water"
                      else "Ground that lost its plants and became bare or muddy between the two pictures = the scar of the flood (orange)."), has_prior=False)


# ------------------------------------------------------------------------------------------------------------- panel
def _hatch_key(fr, x, y, label, size=17):
    """A key row with a hatched swatch."""
    from matplotlib.patches import Rectangle

    th = fr.theme
    fr.ax.add_patch(Rectangle((x + 4, y - 17), 26, 20, fc=th.bg, ec=th.muted, lw=0.6, hatch="////", zorder=20))
    fr.fit_text(x + 48, y, label, size, 480)


def _panel(R: dict, theme):
    from ..sar import floods as SF

    c = R["colours"]

    def draw(fr, info):
        th = fr.theme
        r = info["rects"]
        bx, by, bw, bh = r["big"]
        fr.fit_text(bx, by + 88, C.fmt_km2(R["km2"]), 96, bw, role="num", colour=c["flood"])
        fr.fit_text(bx + 2, by + 124, R.get("what_line") or f"of {R['what']} on {SF.nice_date(R['after_date'])}", 22, bw, colour=th.ink)
        share = 100 * R["km2"] / R["seen_km2"] if R["seen_km2"] else 0
        if R.get("lag_text"):
            fr.fit_text(bx + 2, by + 150, f"{R['lag_text']} · {share:.1f} % of the {C.fmt_km2(R['seen_km2'])} seen on both dates", 18, bw, colour=th.ink)
        else:
            fr.fit_text(bx + 2, by + 150, f"{share:.1f} % of the {C.fmt_km2(R['seen_km2'])} seen on both dates inside the map", 18, bw, colour=th.muted)
        word = {"admin3": "municipality", "admin2": "district", "admin1": "region"}.get(R["district_level"], "district")
        rows = [(q["name"], q["km2"], f"{100 * q['share']:.0f} %") for q in R["rows"] if q["km2"] > 0.005]
        if len(rows) > 1:
            C.bars(fr, r["chart"], rows, title=f"{R['what'].upper()} BY {word.upper()} · share of the {word} seen", colour=c["flood"],
                   most=6 if fr.orientation == "landscape" else 5, size=18)
        else:
            x, y, w, h = r["chart"]
            fr.fit_text(x, y + 18, "HOW IT WAS FOUND", 19, w, role="bold", colour=th.muted)
            fr.note(R["steps"][-3:], x=x, y=y + 48, size=16, width=w)
        from ..sar import floods as _SF

        d_ = _SF.nice_date(R["after_date"])
        entries = [(c["flood"], f"New water on {d_} (flood)" if R["target"] == "water" else f"Scar of the flood on {d_} (mud, bare ground)")]
        if R.get("has_prior") or info["kind"] == "pair":
            entries.append((c["prior"], "Water already there before the flood"))
        entries.append((c["permanent"], "Rivers and lakes (permanent water)"))
        x0, y0, w0, h0 = r["key"]
        C.key(fr, (x0, y0, w0, h0), entries, cols=1, size=17, gap=26)
        _hatch_key(fr, x0, y0 + 22 + len(entries) * min(26, h0 / max(len(entries) + 1, 1)), "No clear view here (cloud, shadow or no data)")
        if r.get("thumbs"):
            fr.note(([R["residual_note"]] if R.get("residual_note") else []) + [R["read"], "Left of the line: before; right of the line: after (orange already marks the new water).", R["how"] + "."],
                    x=r["thumbs"][0], y=r["thumbs"][1] + 24, size=17, width=r["thumbs"][2])
        elif info["kind"] == "pair":
            x, y, w, h = r["key"]
            fr.fit_text(x, y + h + 4, R["read"], 16, r["chart"][0] + r["chart"][2] - x, colour=fr.theme.muted)

    return draw


# -------------------------------------------------------------------------------------------------------------- make
def _command(p: dict) -> str:
    c = ["python -m gismaps.floodchange"]
    if p.get("preset"):
        c.append(f"--preset {p['preset']}")
    else:
        if p.get("event"):
            c.append(f"--event {p['event']}")
        elif p.get("lat") is not None:
            c.append(f"--lat {p['lat']:g} --lon {p['lon']:g} --radius-km {p['radius_km']:g}")
        elif p.get("region"):
            c.append(f'--country "{p["country"]}" --region "{p["region"]}"')
        elif p.get("box"):
            c.append("--box " + ",".join(f"{v:g}" for v in p["box"]))
        if not p.get("event"):
            c.append(f"--before {p['before'][0]}:{p['before'][1]} --after {p['after'][0]}:{p['after'][1]}")
        c.append(f"--method {p['method']}")
    P = PRESETS.get(p.get("preset") or "", {})
    for k, d in (("theme", P.get("theme", "classic_dark")), ("view", P.get("view", "true")), ("water_index", P.get("water_index", "mndwi")),
                 ("orientation", "landscape"), ("divider", "vertical"), ("background", None), ("palette", None)):
        if p.get(k) not in (None, "") and p.get(k) != d:
            c.append(f"--{k.replace('_', '-')} {p[k]}")
    c.append("--outputs " + ",".join(p["outputs"]))
    if not p.get("fast", True):
        c.append("--full")
    if p.get("author") is None:
        c.append("--no-author")
    elif p["author"] != CR.AUTHOR:
        c.append(f'--author "{p["author"]}"')
    return " ".join(c)


def cli(**choices) -> str:
    """The command line of a set of ``make`` choices."""
    from ..sar import floods as SF

    p = dict(choices)
    P = preset_choices(p["preset"]) if p.get("preset") else {}
    p.setdefault("method", P.get("method", "s1"))
    p["outputs"] = parse_outputs(p.get("outputs") or OUTPUTS)
    for k in ("before", "after"):
        if p.get(k):
            p[k] = list(SF.parse_window(p[k], k))
    p.setdefault("author", CR.AUTHOR)
    return _command(p)


def code(**choices) -> str:
    """The Python lines of a set of ``make`` choices."""
    args = ", ".join(f"{k}={v!r}" for k, v in choices.items() if v not in (None, ""))
    return "from gismaps.floodchange import explore\n" + f"made = explore.make({args})"


def make(preset=None, method=None, event=None, country=None, region=None, lat=None, lon=None, radius_km=None, box=None, before=None, after=None,
         theme=None, background=None, palette=None, view=None, water_index=None, orientation="landscape", divider="vertical", outputs=OUTPUTS, fast=True,
         route="auto", project=None, title=None, author=CR.AUTHOR, out_dir="out", name=None, cache=None, film_seconds=None, log=print, **algo) -> dict:
    """A flood before and after: slider film, slider poster, side-by-side poster and web page.

    Parameters
    ----------
    preset : one of ``PRESETS`` (fills every argument left as None)
    method : "s1" (radar, sees through cloud) or "s2" (optical: true or false colour + water index)
    event : an id of the flood catalogue (``gismaps.sar.events(...)``): its place and dates
    country, region, lat, lon, radius_km, box : where; before, after : date windows ("2022-03-01:2022-04-30")
    view : "true" or "false" colour (s2); water_index : "mndwi" or "ndwi" (s2)
    outputs : slider, slider_poster, pair, page
    **algo : s1: change_db, threshold_db, max_slope, max_height, min_cells; s2: threshold, min_cells, prefer ("clear"/"first")
    """
    P = preset_choices(preset) if preset else {}
    method = method or P.get("method", "s1")
    if method not in ("s1", "s2"):
        raise ValueError(f"method must be \"s1\" (radar) or \"s2\" (optical) (got {method!r})")
    ev = None
    if event:
        from ..sar import catalogue

        ev = catalogue.get(event, cache=cache, log=log)
        (b0, b1), (a0, a1) = catalogue.windows(ev)
        before, after = before or (b0, b1), after or (a0, a1)
        box = box or catalogue.box_of(ev)
        country = country or ev.get("country")
    point = lat is not None and lon is not None
    if P and not (point or box is not None or country):
        box, country = P.get("box"), P.get("country")
    before, after = before or P.get("before"), after or P.get("after")
    if not (before and after):
        raise ValueError("say when: before= and after= date windows (or an event= of the catalogue, or a preset=)")
    theme = theme or P.get("theme", "classic_dark")
    view = view or P.get("view", "true")
    water_index = water_index or P.get("water_index", "mndwi")
    outputs = parse_outputs(outputs)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    where = C.locate(country=None if (box is not None and not region) or point else country, region=region, lat=lat, lon=lon, radius_km=radius_km, box=box,
                     cache=cache)
    if box is not None and not point and country:
        hit = C.places.B.country_code(country)
        if hit:
            where["isos"], where["country"] = [hit[0]], hit[1]
    if P and not point:
        where["label"] = P.get("label", where["label"])
    if ev and not P:
        where["label"] = ev.get("name") or where["label"]
    th = T.get(theme, background=background, palette=palette)
    algo = {**P.get("algo", {}), **algo}
    if method == "s1":
        R = run_s1(where, before, after, th, fast, route, project, cache, log, **algo)
    else:
        R = run_s2(where, before, after, th, fast, view, water_index, cache=cache, log=log, **algo)
    from ..sar import floods as SF

    # a picture taken days after the flood shows the water still standing then, not the flood at its peak: say so
    if P.get("event_date") and R.get("target") == "water":
        lag = (dt.date.fromisoformat(R["after_date"][:10]) - dt.date.fromisoformat(P["event_date"])).days
        R["event_date"], R["days_after"] = P["event_date"], lag
        if lag >= 3:
            R["what_line"] = f"of water still standing on {SF.nice_date(R['after_date'])}"
            R["lag_text"] = f"{lag} days after the flood of {SF.nice_date(P['event_date'])}"
            R["residual_note"] = (f"The after picture is the first clear one, {lag} days after the flood of {SF.nice_date(P['event_date'])}: orange is "
                                  "the water still standing then (residual water), not the flood at its peak.")
    place = where["label"]
    ttl = title or P.get("title") or f"{place}: before and after the flood"
    sub = (f"{R['how']}. {R['before_label']}; {R['after_label']}. Grid {R['grid']['cell_m']:g} m. "
           + ("Radar sees through cloud; water under trees and between buildings is not seen." if method == "s1" else "Clouds and their shadows are left out."))
    stem = name or (f"floodchange_{preset}" if preset else f"floodchange_{method}_{C.plain(place).replace(' ', '_')[:40]}_{R['after_date']}")
    if theme != P.get("theme") and not name:                    # (one file per look: several looks never overwrite each other)
        stem += f"_{theme}"
    poster_scale, film_scale = (0.5, 0.5) if fast else (2.0, 1.0)
    common = dict(theme=theme, background=background, palette=palette, orientation=orientation, title=ttl, subtitle=sub, credits=R["credits"], author=author,
                  cache=cache, log=log, kicker="Flood · before and after")
    st = C.Stage(where, R["grid"], scale=poster_scale, **common)
    panel = _panel(R, th)
    L0 = C.Layer(R["before_pic"], R["before_label"])
    L1 = C.Layer(R["after_pic"], R["after_label"] + (": orange = new water" if R["target"] == "water" else ": orange = scar of the flood"))
    made = {}
    if "slider" in outputs:
        stf = C.Stage(where, R["grid"], scale=film_scale, geo=st.geo, names=st.names_in, **common)
        res = C.slider_film(stf, [L0, L1], out / f"{stem}_slider.mp4", panel=panel, divider=divider, gif=out / f"{stem}_slider.gif", sweep=10.0, seconds=film_seconds, log=log)
        made["video"], made["gif"] = res["video"], res.get("gif")
    if "slider_poster" in outputs:
        made["slider_poster"] = C.slider_poster(st, L0, L1, out / f"{stem}_slider_poster.png", panel=panel, divider=divider)
    if "pair" in outputs:
        made["pair"] = C.side_by_side(st, [L0, C.Layer(R["after_plain"], R["after_label"]), C.Layer(R["extent"], "Flood extent" if R["target"] == "water" else "Scar of the flood")], out / f"{stem}_pair.png",
                                      panel=panel)
    if "page" in outputs:
        made["page"] = write_page(out / f"{stem}.html", R, ttl, sub, author, th)
    params = dict(preset=preset, method=method, event=event, country=country, region=region, lat=lat, lon=lon, radius_km=radius_km,
                  box=list(box) if box is not None else None, before=list(SF.parse_window(before, "before")), after=list(SF.parse_window(after, "after")),
                  theme=theme, background=background, palette=palette, view=view, water_index=water_index, orientation=orientation, divider=divider,
                  outputs=list(outputs), fast=fast, route=route, author=author, algo=algo)
    nums = dict(R["numbers"])
    nums = {k: (v if not isinstance(v, (np.floating, np.integer)) else v.item()) for k, v in nums.items()}
    rec = dict(explorer="floodchange", made=dt.datetime.now().isoformat(timespec="seconds"), command=_command(params),
               place=dict(label=place, box=[round(v, 5) for v in where["box"]], isos=where.get("isos")), parameters=params,
               numbers=dict(flooded_km2=round(R["km2"], 3), seen_km2=round(R["seen_km2"], 3), after_date=R["after_date"], before_dates=R["before_dates"],
                            cell_m=R["grid"]["cell_m"], route=R["route"], detail=nums,
                            **({"flood_date": R["event_date"], "after_picture_days_after_flood": R["days_after"]} if R.get("event_date") else {})),
               measured=R["what"], method_steps=R["steps"], title=ttl, subtitle=sub, story=P.get("story"), facts=P.get("facts", []), note=" ".join(x for x in (R.get("residual_note"), P.get("note")) if x) or None,
               credits=R["credits"] + st.geo["credits"], author_line=CR.author_line(author), files={k: Path(v).name for k, v in made.items() if v})
    (out / f"{stem}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    made["json"] = out / f"{stem}.json"
    made["numbers"] = rec["numbers"]
    log(f"flooded {C.fmt_km2(R['km2'])} on {R['after_date']}; made: {', '.join(k for k in made if k != 'numbers')}")
    return made


def write_page(path, R, title, subtitle, author, th) -> Path:
    """An interactive before/after page: drag the line; the flood extent as a third picture under a button."""
    from PIL import Image

    path = Path(path)
    names = []
    for key, pic in (("before", R["before_pic"]), ("after", R["after_pic"]), ("extent", R["extent"])):
        im = Image.fromarray((np.clip(pic, 0, 1) * 255).astype("uint8"))
        if im.width > 1600:
            im = im.resize((1600, int(1600 * im.height / im.width)), Image.LANCZOS)
        fn = f"{path.stem}_{key}.jpg"
        im.convert("RGB").save(path.parent / fn, quality=88, optimize=True)
        names.append(fn)
    c = R["colours"]
    who = CR.author_line(author) or ""
    legend = "".join(f'<span class="k"><i style="background:{col}"></i>{lab}</span>' for col, lab in
                     ((c["flood"], "New water (flood)"), (c["prior"], "Water before"), (c["permanent"], "Permanent water")))
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{margin:0;background:{th.bg};color:{th.ink};font:16px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}main{{max-width:1100px;margin:0 auto;padding:16px}}
h1{{font-size:clamp(20px,4vw,30px);margin:8px 0}}p{{color:{th.muted};margin:6px 0 12px}}.sw{{position:relative;touch-action:none;user-select:none;line-height:0}}
.sw img{{width:100%;display:block}}.b{{position:absolute;inset:0}}.l{{position:absolute;top:0;bottom:0;width:3px;margin-left:-1.5px;background:{th.accent}}}
.t{{position:absolute;top:10px;background:{th.ink};color:{th.bg};font:600 15px system-ui;padding:6px 10px;border-radius:7px;line-height:1.2}}.tl{{left:10px}}.tr{{right:10px}}
input[type=range]{{width:100%;height:44px;accent-color:{th.accent}}}button{{min-height:44px;padding:0 16px;border-radius:8px;border:1px solid {th.muted};background:transparent;color:{th.ink};font:inherit;cursor:pointer}}
.k{{display:inline-flex;align-items:center;gap:6px;margin:4px 12px 4px 0;font-size:14px}}.k i{{width:16px;height:16px;border-radius:3px;display:inline-block}}
small{{display:block;color:{th.muted};margin-top:12px;font-size:13px}}.big{{font-size:clamp(26px,6vw,44px);font-weight:700;color:{c['flood']}}}</style></head>
<body><main><h1>{title}</h1><p>{subtitle}</p><div class="big">{C.fmt_km2(R['km2'])}</div><p>of new water on {R['after_date']}</p>
<div class="sw" id="sw"><img id="ai" src="{names[1]}" alt="after"><div class="b" id="b"><img src="{names[0]}" alt="before"></div><div class="l" id="l"></div>
<span class="t tl">{R['before_label']}</span><span class="t tr" id="tr">{R['after_label']}</span></div>
<input type="range" id="r" min="0" max="100" value="50" aria-label="Move the line between before and after">
<button id="x" type="button">Show the flood extent on the right</button><div>{legend}</div>
<small>{who}{' · ' if who else ''}{' · '.join(R['credits'])}</small></main>
<script>const r=document.getElementById('r'),b=document.getElementById('b'),l=document.getElementById('l'),s=document.getElementById('sw'),ai=document.getElementById('ai'),x=document.getElementById('x');
function u(){{b.style.clipPath='inset(0 '+(100-r.value)+'% 0 0)';l.style.left=r.value+'%';}}r.addEventListener('input',u);
function mv(e){{const q=s.getBoundingClientRect();r.value=Math.max(0,Math.min(100,(e.clientX-q.left)/q.width*100));u();}}
s.addEventListener('pointerdown',mv);s.addEventListener('pointermove',e=>{{if(e.buttons)mv(e);}});
let ext=false;x.addEventListener('click',()=>{{ext=!ext;ai.src=ext?'{names[2]}':'{names[1]}';x.textContent=ext?'Show the picture after the flood':'Show the flood extent on the right';}});u();</script>
</body></html>"""
    path.write_text(html, encoding="utf-8")
    return path
