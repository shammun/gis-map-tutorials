"""gismaps.sar.floods: a flood map of any place from Sentinel-1 radar, as a poster, a GIF, a film and a web page.

    from gismaps.sar import floods
    made = floods.make(preset="sylhet_2022", outputs=("poster", "gif", "video", "page"))
    made = floods.make(country="Bangladesh", region="Sunamganj", before=("2022-03-01", "2022-04-30"),
                       after=("2022-06-17", "2022-06-25"), theme="paper_atlas")
    made = floods.make(country="Bangladesh", region="Sylhet", years="2019-2024", events="all")     # how often each place flooded

    python -m gismaps.sar floods --preset sylhet_2022 --outputs poster,gif,video,page
    python -m gismaps.sar floods --lat 26.9 --lon 67.9 --radius-km 90 --before 2022-06-01:2022-06-30 --after 2022-08-25:2022-09-10

Two routes read the same radar pictures and feed the same steps (``gismaps.sar.flooding``):

``route="stac"``  no key, no account: Sentinel-1 RTC from the Microsoft Planetary Computer (``gismaps.sar.s1``)
``route="gee"``   Google Earth Engine (``gismaps.sar.gee``; needs a free cloud project registered for Earth Engine)
``route="auto"``  Earth Engine when a project is set (``project=`` or the environment variable
                  ``GOOGLE_CLOUD_PROJECT``) and it can be reached, else the no-key route
"""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path

import numpy as np

from .. import credit
from . import flooding as F
from . import places as PL
from . import radar
from . import s1
from . import sheet as SH

OUTPUTS = ("poster", "gif", "video", "page")
CHARTS = ("districts", "timeline", "steps")
MAX_CELLS = (1.4e6, 5.0e6)                    # grid cells read at most (FAST, FULL)

PRESETS = {
    "sylhet_2022": dict(
        label="Sylhet and Sunamganj, June 2022", box=(90.60, 24.30, 92.30, 25.25), country="Bangladesh",
        before=("2022-03-01", "2022-04-30"), after=("2022-06-17", "2022-06-25"), theme="classic_dark", chart="districts",
        title="North-east Bangladesh under water, June 2022",
        story="In mid-June 2022 record rain over the Meghalaya hills of India ran down into the haor basin of north-east Bangladesh. "
              "On 19 June the United Nations, quoting the national Flood Forecasting and Warning Centre, reported around 94 per cent of "
              "Sunamganj district and over 84 per cent of Sylhet district submerged; three days later an estimated 7.2 million people "
              "in nine districts were affected.",
        facts=[dict(text="\"around 94 percent of Sunamganj and over 84 percent of Sylhet are submerged\" (Flood Forecasting and Warning Centre)",
                    source="Office of the UN Resident Coordinator in Bangladesh, Severe flash floods, Situation Update 1, 19 June 2022",
                    url="https://bangladesh.un.org/en/download/109248/186873"),
               dict(text="\"An estimated 7.2 million people are affected\" in nine north-eastern districts",
                    source="Office of the UN Resident Coordinator in Bangladesh, Situation Update 2, 22 June 2022",
                    url="https://bangladesh.un.org/en/187390-severe-flash-floods-situation-update-2-22-june-2022")],
        note="The haors (wide shallow basins) fill with water every monsoon. Against a dry-season picture the map shows that seasonal "
             "water together with the flood."),
    "sindh_2022": dict(
        label="Sindh, Pakistan, 2022", box=(66.85, 26.30, 69.15, 27.75), country="Pakistan",
        before=("2022-06-01", "2022-06-30"), after=("2022-08-25", "2022-09-12"), theme="paper_atlas", chart="districts",
        title="Sindh, Pakistan: the Indus plain as a lake, 2022",
        story="The 2022 monsoon floods affected 33 million people in Pakistan and more than 1,730 lost their lives (World Bank, "
              "28 October 2022). West of the Indus in Sindh the water could not drain back to the river and stood for months "
              "around Dadu, Larkana and Lake Manchar.",
        facts=[dict(text="\"The floods affected 33 million people and more than 1730 lost their lives\"",
                    source="World Bank press release, 28 October 2022 (post-disaster needs assessment)",
                    url="https://www.worldbank.org/en/news/press-release/2022/10/28/pakistan-flood-damages-and-economic-losses-over-usd-30-billion-and-reconstruction-needs-over-usd-16-billion-new-assessme"),
               dict(text="\"about 75,000 km2 of lands appear to be affected with flood waters\" (all Pakistan, 1 to 29 August 2022, from VIIRS)",
                    source="UNOSAT, FL20220808PAK, through the Humanitarian Data Exchange",
                    url="https://data.humdata.org/dataset/satellite-detected-water-extents-between-01-and-29-august-2022-over-pakistan")]),
    "punjab_2025": dict(
        label="Chenab river, Punjab, August 2025", box=(73.00, 31.80, 74.55, 32.78), country="Pakistan",
        before=("2025-06-01", "2025-07-05"), after=("2025-08-27", "2025-09-03"), theme="ocean_deep", chart="districts",
        title="The Chenab out of its bed, Punjab, late August 2025",
        story="In the last days of August 2025 the Chenab, the Ravi and the Sutlej flooded the plains of Pakistani Punjab. "
              "The Copernicus Emergency Management Service (activation EMSR838) mapped 87,554 hectares of flooded land in its "
              "Rasoo Nagar area on the Chenab from the Sentinel-1 picture of 28 August 2025: the same satellite this map uses.",
        facts=[dict(text="Flooded area 87,554.4 ha in the area of interest Rasoo Nagar, from Sentinel-1 of 28 August 2025",
                    source="Copernicus Emergency Management Service (© 2025 European Union), EMSR838",
                    url="https://rapidmapping.emergency.copernicus.eu/EMSR838")]),
    "feni_2024": dict(
        label="Feni and Noakhali, August 2024", box=(90.70, 22.55, 91.80, 23.45), country="Bangladesh",
        before=("2024-06-20", "2024-08-15"), after=("2024-08-22", "2024-09-02"), theme="nordic_light", chart="districts",
        title="South-east Bangladesh, August 2024: water where it rarely stands",
        story="From about 20 August 2024 flash floods covered Feni, Noakhali, Cumilla and Lakshmipur, districts that do not flood "
              "every year. By 30 August some 5.8 million people were affected and 52 deaths were confirmed (humanitarian "
              "coordination team situation report 2).",
        facts=[dict(text="\"some 5.8 million people in the northeastern and southeastern regions have been affected\"; 52 confirmed deaths as of 30 August 2024",
                    source="ICCG/HCTT, Bangladesh: Eastern Flash Floods 2024, Situation Report No. 02 (as of 30 August 2024)",
                    url="https://bangladesh.un.org/bn/download/167837/277637")]),
}


# ----------------------------------------------------------------------------------------------------- small helpers
def parse_outputs(outputs) -> tuple:
    if isinstance(outputs, str):
        outputs = [o.strip().lower() for o in outputs.replace("+", ",").split(",") if o.strip()]
    out = tuple(dict.fromkeys("video" if o in ("mp4", "film", "movie") else "page" if o in ("html", "interactive") else o for o in outputs))
    bad = [o for o in out if o not in OUTPUTS]
    if bad or not out:
        raise ValueError(f"outputs must be any of {', '.join(OUTPUTS)} (got {outputs!r})")
    return out


def parse_window(w, what: str) -> tuple[str, str]:
    """("2022-06-17", "2022-06-25") from a pair, or from "2022-06-17:2022-06-25" / "2022-06-17/2022-06-25"."""
    if isinstance(w, str):
        w = [p.strip() for p in w.replace("/", ":").replace(" to ", ":").split(":") if p.strip()]
    try:
        a, b = (dt.date.fromisoformat(str(v)[:10]) for v in w)
    except Exception:  # noqa: BLE001
        raise ValueError(f"{what} must be two dates such as (\"2022-06-17\", \"2022-06-25\") (got {w!r})") from None
    if b < a:
        raise ValueError(f"{what}: the first date must come before the second (got {a} to {b})")
    if a < dt.date(2014, 10, 3):
        raise ValueError(f"{what}: Sentinel-1 pictures start in October 2014 (got {a})")
    if b > dt.date.today():
        b = dt.date.today()
    return a.isoformat(), b.isoformat()


def nice_date(d: str) -> str:
    x = dt.date.fromisoformat(d[:10])
    return f"{x.day} {x.strftime('%b %Y')}"


def nice_span(a: str, b: str) -> str:
    x, y = dt.date.fromisoformat(a[:10]), dt.date.fromisoformat(b[:10])
    if x == y:
        return nice_date(a)
    if x.year == y.year:
        return f"{x.day} {x.strftime('%b')} to {y.day} {y.strftime('%b %Y')}"
    return f"{nice_date(a)} to {nice_date(b)}"


def km2(v: float) -> str:
    return f"{v:,.0f} km²" if v >= 100 else f"{v:,.1f} km²"


def slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in PL.plain(text)).strip("_")[:48] or "place"


def pick_route(route: str = "auto", project=None, log=print) -> str:
    """ "stac" or "gee": what ``route="auto"`` means here and now."""
    route = (route or "auto").lower()
    if route in ("stac", "pc", "planetary_computer", "nokey", "no-key"):
        return "stac"
    if route not in ("auto", "gee", "earthengine"):
        raise ValueError(f"route must be \"auto\", \"gee\" or \"stac\" (got {route!r})")
    from . import gee

    pid = gee.project_id(project)
    if route == "auto" and not pid:
        return "stac"
    try:
        gee.init(pid)
        return "gee"
    except Exception as e:  # noqa: BLE001
        if route != "auto":
            raise
        log(f"Earth Engine is not reachable ({str(e)[:140]}); using the no-key route instead")
        return "stac"


# --------------------------------------------------------------------------------------------------------- the data
def prepare(where: dict, before, after, pol: str = "VV", speckle: str = "lee", speckle_size: int = 5, water_months: int = 10,
            fast: bool = True, route: str = "stac", project=None, max_dates: int = 6, reference: int = 4, cache=None, log=print, grid=None) -> dict:
    """Steps 1 to 4 for a place and two date windows, and the helper layers: everything ``flooding.detect`` needs.

    Returns dict(grid, track, orbit, before_db, before_dates, after (list of dict(date, db, cover)), permanent,
    slope, height, seasonality, steps (text lines of what was done), route, years)."""
    pol = pol.upper()
    if pol not in ("VV", "VH"):
        raise ValueError(f"polarisation must be \"VV\" or \"VH\" (got {pol!r})")
    before, after = parse_window(before, "before"), parse_window(after, "after")
    if before[1] >= after[0]:
        raise ValueError(f"the before window ({before[0]} to {before[1]}) must end before the after window starts ({after[0]})")
    g = grid or s1.grid(where["box"], MAX_CELLS[0 if fast else 1])
    log(f"grid: {g['shape'][1]} x {g['shape'][0]} cells of {g['cell_m']:g} m")
    src = s1 if route == "stac" else __import__("gismaps.sar.gee", fromlist=["x"])
    if route == "gee":
        src.init(src.project_id(project))
    steps = []
    # 1. orbit selection
    B = src.passes(src.search(g["box"], *before, log=log), g["box"])
    A = src.passes(src.search(g["box"], *after, log=log), g["box"])
    if not A:
        raise ValueError(f"no Sentinel-1 picture of this place between {after[0]} and {after[1]}: widen the after dates (the satellite returns every 6 to 12 days)")
    if not B:
        raise ValueError(f"no Sentinel-1 picture of this place between {before[0]} and {before[1]}: widen the before dates")
    ch = s1.choose_track([p for p in B if pol in p["pols"]], [p for p in A if pol in p["pols"]])
    steps.append(f"Orbit: track {ch['track']} ({ch['orbit']}), the track with pictures in both windows that covers most of the map ({100 * ch['cover']:.0f} %). "
                 f"{len(A)} passes after and {len(B)} before were on offer.")
    log(f"track {ch['track']} ({ch['orbit']}): before {', '.join(p['date'] for p in ch['before'])}; after {', '.join(p['date'] for p in ch['after'])}")
    # 2. reference picture: the latest few passes before the event
    ref = ch["before"][-int(reference):]
    looks = max(4.4, 4.4 * (g["cell_m"] / 20.0) ** 2)
    before_lin = src.composite(ref, g, pol, cache=cache, log=log)
    steps.append(f"Reference: the median of {len(ref)} passes, {nice_span(ref[0]['date'], ref[-1]['date'])}.")
    # 3. + 4. speckle filter, decibels
    filt = (lambda a: radar.lee(a, speckle_size, looks)) if speckle == "lee" else (lambda a: radar.speckle(a, speckle, speckle_size))
    before_db = radar.to_db(filt(before_lin))
    afters = []
    use = ch["after"] if len(ch["after"]) <= max_dates else [ch["after"][int(round(i))] for i in np.linspace(0, len(ch["after"]) - 1, max_dates)]
    for p in use:
        lin = src.read_pass(p, g, pol, cache=cache, log=log)
        afters.append(dict(date=p["date"], time=p["time"], platform=p["platform"], db=radar.to_db(filt(lin)), cover=float(np.isfinite(lin).mean())))
    steps.append(f"Speckle: {speckle} filter, {speckle_size} x {speckle_size} cells, on linear power; each {g['cell_m']:g} m cell is already the mean of "
                 f"{(g['cell_m'] / 10) ** 2:.0f} cells of 10 m. Then decibels.")
    # helper layers (always the open files of the no-key route: small, cached)
    season = s1.surface_water(g, "seasonality", cache, log)
    permanent = np.nan_to_num(season, nan=0.0) >= float(water_months)
    try:
        dem = s1.elevation(g, cache, log)
        dem = np.where(np.isfinite(dem), dem, 0.0)
        slope = radar.slope_deg(dem, g["dx"] * 111320.0 * math.cos(math.radians(float(g["lat"].mean()))), g["dy"] * 110574.0)
        height = radar.height_above_water(dem, permanent)
    except Exception as e:  # noqa: BLE001  (no height model: the terrain masks are skipped, and said so)
        log(f"height model not available ({type(e).__name__}): the slope and height masks are skipped")
        dem = slope = height = None
    years = sorted({p["date"][:4] for p in ref} | {a["date"][:4] for a in afters})
    return dict(grid=g, where=where, pol=pol, track=ch["track"], orbit=ch["orbit"], before_db=before_db, before_dates=[p["date"] for p in ref], after=afters,
                permanent=permanent, seasonality=season, dem=dem, slope=slope, height=height, steps=steps, route=route, years=years,
                windows=dict(before=before, after=after), speckle=(speckle, speckle_size), offered=dict(before=len(B), after=len(A)))


def analyse(d: dict, method="both", change_db=-3.0, threshold_db="auto", max_slope=5.0, max_height=20.0, min_cells=8, which="peak", log=print) -> dict:
    """Steps 5 to 8 for every date after the event, and the numbers of the map.

    ``which`` picks the date of the poster: "peak" (largest flooded area), "first", "last" or a date "YYYY-MM-DD"."""
    g, where = d["grid"], d["where"]
    inside = F.outline_mask(g, where.get("shape"))
    runs = []
    for a in d["after"]:
        r = F.detect(d["before_db"], a["db"], d["permanent"], d["slope"], d["height"], d["pol"], method, change_db, threshold_db, max_slope, max_height, min_cells, log)
        r.update(date=a["date"], km2=F.area_km2(r["flood"], g, inside), seen_km2=F.area_km2(r["seen"], g, inside))
        runs.append(r)
        log(f"  {a['date']}: threshold {r['threshold']:.1f} dB ({r['threshold_how']}); flooded {km2(r['km2'])}")
    if which in ("peak", None, ""):
        k = int(np.argmax([r["km2"] for r in runs]))
    elif which == "first":
        k = 0
    elif which == "last":
        k = len(runs) - 1
    else:
        hit = [i for i, r in enumerate(runs) if r["date"] == str(which)[:10]]
        if not hit:
            raise ValueError(f"no picture on {which}; the dates are {', '.join(r['date'] for r in runs)}")
        k = hit[0]
    top = runs[k]
    D = F.districts(g, where.get("isos") or [])
    rows = F.by_district(top["flood"], g, D, inside, top["seen"])
    box_km2 = F.area_km2(inside, g)
    nums = dict(date=top["date"], flooded_km2=top["km2"], seen_km2=top["seen_km2"], outline_km2=box_km2, share_of_seen=top["km2"] / top["seen_km2"] if top["seen_km2"] else 0.0,
                permanent_km2=F.area_km2(d["permanent"], g, inside), water_before_km2=F.area_km2(top["water_before"], g, inside),
                masked_km2=F.area_km2(top["masked"], g, inside), threshold_db=top["threshold"], threshold_how=top["threshold_how"], ashman_d=top["ashman_d"],
                cells_kept=top["kept"], cell_m=g["cell_m"], track=d["track"], orbit=d["orbit"], polarisation=d["pol"],
                before_dates=d["before_dates"], after_dates=[r["date"] for r in runs], by_date=[dict(date=r["date"], km2=round(r["km2"], 2), threshold_db=round(r["threshold"], 2)) for r in runs],
                districts=[dict(name=r["name"], km2=round(r["km2"], 2), share=round(r["share"], 4), seen_km2=round(r["district_km2"], 1)) for r in rows[:12]],
                district_level=D["level"])
    steps = d["steps"] + [
        f"Open water: darker than {top['threshold']:.1f} dB in {d['pol']} ({top['threshold_how']}).",
        f"Change: at least {abs(change_db):g} dB darker than the reference." if method != "threshold" else "Change: not used (method \"threshold\").",
        f"Masks: permanent water (JRC Global Surface Water, water in at least {int(round(d.get('water_months', 10)))} months of the year), slopes steeper than {max_slope:g}°"
        + (f", cells more than {max_height:g} m above the nearest permanent water." if max_height is not None and d["height"] is not None else "."),
        f"Minimum mapping unit: groups of fewer than {min_cells} cells dropped ({min_cells * g['km2'] * 100:.1f} ha).",
    ]
    return dict(runs=runs, top=k, numbers=nums, rows=rows, inside=inside, districts=D, steps=steps)


# ------------------------------------------------------------------------------------------------------ the pictures
class Picture:
    """Turns the layers of one event into the colours of the map."""

    def __init__(self, d: dict, an: dict, theme):
        self.d, self.an, self.th = d, an, theme
        self.c = SH.colours(theme)
        self.before = SH.radar_rgb(d["before_db"], theme)
        self.afters = [SH.radar_rgb(a["db"], theme) for a in d["after"]]
        # order in which new water is revealed in a film: the darkest (smoothest, deepest) water first
        self.rank = [np.nan_to_num(a["db"], nan=0.0) for a in d["after"]]

    def radar(self, k: int | None) -> np.ndarray:
        """The grey radar picture: ``None`` = the reference before the event, else the k-th date after."""
        return (self.before if k is None else self.afters[k]).copy()

    def water(self, rgb: np.ndarray, k: int | None = None) -> np.ndarray:
        SH.paint(rgb, self.d["permanent"], self.c["permanent"], 0.92)
        return rgb

    def flood(self, k: int, grow: float = 1.0, backdrop: str = "after") -> np.ndarray:
        """The flood map of date k: grey radar, water that was there before (pale blue), permanent water (blue), new
        water (orange). ``grow`` (0..1) reveals the new water from its darkest cells to its edges (films)."""
        r = self.an["runs"][k]
        rgb = self.radar(k if backdrop == "after" else None)
        rgb = 0.55 * rgb + 0.45 * SH.T.rgb(self.c["radar_lo"] if self.th.mood == "dark" else self.c["radar_hi"])     # calmer ground under the colours
        SH.paint(rgb, ~r["seen"], self.c["unseen"], 1.0)
        SH.paint(rgb, r["water_before"], self.c["prior"], 0.85)
        SH.paint(rgb, self.d["permanent"], self.c["permanent"], 0.95)
        m = r["flood"]
        if grow < 1.0:
            lim = np.quantile(self.rank[k][m], grow) if m.any() else 0.0
            m = m & (self.rank[k] <= lim)
        SH.paint(rgb, m, self.c["flood"], 0.95)
        return rgb


def credits_for(d: dict) -> list[str]:
    years = "–".join(sorted({d["years"][0], d["years"][-1]}))
    first = ("Contains modified Copernicus Sentinel data " + years + (" (processed in Google Earth Engine)" if d["route"] == "gee" else " (RTC: Microsoft Planetary Computer)"))
    return [first, "Permanent water: JRC Global Surface Water, source EC JRC/Google",
            "Heights: Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA"]


def _panels(sh: SH.Sheet, d: dict, an: dict, pic: Picture, chart: str, icon: str | None):
    """What stays still beside the map: the key and the two small radar pictures."""
    c = pic.c

    def draw(fr):
        sh.key(fr, [(c["flood"], "New water (flood)"), (c["prior"], "Water before the event"), (c["permanent"], "Permanent water (JRC)"), (c["unseen"], "Not seen by this pass")],
               cols=2 if sh.orientation == "landscape" else 1, size=18)
        step = max(1, d["before_db"].shape[1] // 420)
        b, a = pic.before[::step, ::step], pic.afters[an["top"]][::step, ::step]
        r = an["runs"][an["top"]]
        sh.thumbs(fr, [b, a], [f"Before · to {nice_date(d['before_dates'][-1])}", f"After · {nice_date(r['date'])}"],
                  heading="THE RADAR PICTURES (dark = smooth water)")
    return draw


def _moving(sh: SH.Sheet, fr, d: dict, an: dict, chart: str, t: float, k: int, icon: str | None, caption: str | None = None, big: bool = True):
    """What moves: the big number, the chart, a caption chip on the map."""
    th = sh.th
    r = an["runs"][k]
    nums = an["numbers"]
    c = SH.colours(th)
    if big:
        x, y, w, h = sh.panels["big"]
        fr.fit_text(x, y + 88, km2(r["km2"] * t), 96, w, role="num", colour=c["flood"])
        fr.text(x + 2, y + 124, f"of new water on {nice_date(r['date'])}: {100 * r['km2'] / max(r['seen_km2'], 1e-9) * t:.0f} % of the", 21, colour=th.muted)
        fr.text(x + 2, y + 150, f"{km2(r['seen_km2'])} the radar saw inside the map", 21, colour=th.muted)
        fr.text(x + 2, y + 175, "new water = flood + seasonal water not in the reference", 16.5, colour=th.muted)
    rect = sh.panels["chart"]
    if not big:                                       # (before the flood is drawn: a line on how to read the grey picture, no empty chart)
        fr.note(["The grey picture is what the radar got back.", "Bright: rough ground, villages, towns.", "Dark: smooth open water, which sends the pulse away."], x=rect[0], y=rect[1] + 24, size=22, width=rect[2])
    elif chart == "districts":
        rows = F.by_district(r["flood"], d["grid"], an["districts"], an["inside"], r["seen"]) if k != an["top"] else an["rows"]
        word = "district" if an["districts"]["level"] == "admin2" else "region"
        SH.bars(fr, rect, [(q["name"], q["km2"], f"{100 * q['share']:.0f} %") for q in rows if q["km2"] > 0], t, title=f"NEW WATER BY {word.upper()} · share of the {word} seen",
                colour=c["flood"], most=6 if sh.orientation == "landscape" else 5)
    elif chart == "timeline":
        runs = an["runs"]
        SH.bars(fr, rect, [(nice_date(q["date"]), q["km2"], "") for q in runs[: k + 1]], t if len(runs) == 1 else 1.0, title="NEW WATER ON EACH PASS OF THE SATELLITE", colour=c["flood"], most=7)
    else:
        kept = r["kept"]
        km = d["grid"]["km2"]
        rows = [("Dark after the event", kept["open_water"]), ("...and much darker than before", kept["candidates"]), ("...and not permanent water", kept["not_permanent"]),
                ("...and on flat, low ground", kept["terrain"]), ("...and in a patch large enough", kept["sieve"])]
        SH.bars(fr, rect, [(a, b * km, "") for a, b in rows], t, title="WHAT EACH STEP KEEPS", colour=c["flood"], most=5)
    if caption:
        chip(sh, fr, caption)


def chip(sh: SH.Sheet, fr, text: str, where: str = "top"):
    """A caption chip on the map (top left)."""
    from matplotlib.patches import FancyBboxPatch

    th = sh.th
    x, y, w, h = sh.rect
    t = fr.text(x + 30, y + 46, text, 25, role="bold", colour=th.bg if th.mood == "dark" else "#ffffff", zorder=31)
    bb = t.get_window_extent(fr.fig.canvas.get_renderer())
    tw = bb.width / sh.scale
    fr.ax.add_patch(FancyBboxPatch((x + 16, y + 16), tw + 28, 44, boxstyle="round,pad=0,rounding_size=8", fc=th.ink if th.mood == "dark" else th.ink, ec="none", alpha=0.92, zorder=30))


def swipe_path(u: float) -> float:
    """Where the before/after line stands (0 = left edge, 1 = right edge) for ``u`` from 0 to 1: it starts at the
    right, sweeps slowly to the left, back to the right, and ends in the middle."""
    e = lambda v: 0.5 - 0.5 * math.cos(math.pi * min(1.0, max(0.0, v)))  # noqa: E731
    if u < 0.38:
        return 1.0 - e(u / 0.38)
    if u < 0.76:
        return e((u - 0.38) / 0.38)
    return 1.0 - 0.5 * e((u - 0.76) / 0.24)


def film(sh: SH.Sheet, pic: Picture, d: dict, an: dict, path, chart: str = "districts", icon=None, fast: bool = True, log=print) -> Path:
    """The film of one event: the picture before, a slow swipe to the picture after, the new water filling in from its
    darkest cells (date by date when the satellite passed several times), the numbers."""
    from ..look import mapkit as MK

    fps = 15 if fast else 30
    page0 = sh.compose(pic.water(pic.radar(None)))
    H, W = page0.shape[:2]
    out = MK.Film(path, (W, H), fps=fps, crf=22 if fast else 19)
    x, y, w, h = (int(round(v * sh.scale)) for v in sh.rect)
    runs = an["runs"]
    k0 = 0 if len(runs) > 1 else an["top"]
    before_cap = f"BEFORE · {nice_span(d['before_dates'][0], d['before_dates'][-1])}"

    def emit(page, t, k, caption, big=True, repeat=1):
        fr = sh.frame_on(page)
        _moving(sh, fr, d, an, chart, t, k, icon, caption, big)
        out.add(fr.image(), repeat)
        fr.close()

    # 1. before (held)
    emit(page0, 0.0, k0, before_cap, big=False, repeat=int(2.0 * fps))
    # 2. swipe to the first picture after
    after_page = sh.compose(pic.water(pic.radar(k0)))
    n = int(5.5 * fps)
    for i in range(n):
        u = swipe_path(i / (n - 1))
        cut = x + int(round(u * w))
        page = page0.copy()
        page[y:y + h, cut:x + w] = after_page[y:y + h, cut:x + w]
        page[y:y + h, max(x, cut - 2):min(x + w, cut + 2)] = (np.asarray(SH.T.rgb(sh.th.accent)) * 255).astype("uint8")
        emit(page, 0.0, k0, f"{before_cap}   |   AFTER · {nice_date(runs[k0]['date'])}", big=False)
    emit(after_page, 0.0, k0, f"AFTER · {nice_date(runs[k0]['date'])}", big=False, repeat=int(1.2 * fps))
    # 3. the new water, date by date
    order = list(range(len(runs))) if len(runs) > 1 else [an["top"]]
    for j, k in enumerate(order):
        n = int((3.4 if j == 0 else 2.2) * fps)
        for i in range(n):
            t = 0.5 - 0.5 * math.cos(math.pi * (i + 1) / n)
            emit(sh.compose(pic.flood(k, t)), t, k, f"NEW WATER · {nice_date(runs[k]['date'])}")
        emit(sh.compose(pic.flood(k, 1.0)), 1.0, k, f"NEW WATER · {nice_date(runs[k]['date'])}", repeat=int((1.0 if j < len(order) - 1 else 0.1) * fps) or 1)
    # 4. end on the date of the poster
    k = an["top"]
    emit(sh.compose(pic.flood(k, 1.0)), 1.0, k, f"NEW WATER · {nice_date(runs[k]['date'])}", repeat=int(3.0 * fps))
    out.close()
    log(f"film: {path} ({out.seconds:.1f} s, {W} x {H})")
    return Path(path)


def words(where: dict, d: dict, an: dict) -> tuple[str, str]:
    n = an["numbers"]
    place = where["label"] if where["kind"] != "box" else (where.get("country") or where["label"])
    title = f"{place}: new water on {nice_date(n['date'])}"
    sub = (f"Sentinel-1 radar, {d['pol']}, track {d['track']} ({d['orbit']}): the picture of {nice_date(n['date'])} against the median of "
           f"{len(d['before_dates'])} passes, {nice_span(d['before_dates'][0], d['before_dates'][-1])}. Cells of {d['grid']['cell_m']:g} m. "
           f"Water under trees and between buildings is not seen.")
    return title, sub


def command(p: dict) -> str:
    """The command line that makes the same map."""
    c = ["python -m gismaps.sar floods"]
    if p.get("preset"):
        c.append(f"--preset {p['preset']}")
        if p.get("event"):
            c.append(f"--event {p['event']}")                 # (the event the newest-data run found, so the command repeats it exactly)
    else:
        if p.get("lat") is not None:
            c.append(f"--lat {p['lat']:g} --lon {p['lon']:g} --radius-km {p['radius_km']:g}")
        elif p.get("country"):
            c.append(f'--country "{p["country"]}"' + (f' --region "{p["region"]}"' if p.get("region") else ""))
        elif p.get("box"):
            c.append("--box " + ",".join(f"{v:g}" for v in p["box"]))
        if p.get("event"):
            c.append(f"--event {p['event']}")
        else:
            c.append(f"--before {p['before'][0]}:{p['before'][1]} --after {p['after'][0]}:{p['after'][1]}")
    D = dict(polarisation="VV", method="both", change_db=-3.0, threshold_db="auto", speckle="lee", speckle_size=5, water_months=10, max_slope=5.0, max_height=20.0,
             min_cells=8, which="peak", route="auto", chart="districts", boundaries="default", orientation="landscape", background=None, palette=None, icon=None, title=None)
    P = PRESETS.get(p.get("preset") or "", {})
    for k, v in D.items():
        if p.get(k) != v and p.get(k) is not None and not (k in P and P[k] == p.get(k)):
            c.append(f"--{k.replace('_', '-')} " + (f'"{p[k]}"' if isinstance(p[k], str) and (" " in p[k] or not p[k]) else f"{p[k]}"))
    if p.get("theme") and p["theme"] != P.get("theme", "classic_dark"):
        c.append(f"--theme {p['theme']}")
    c.append("--outputs " + ",".join(p["outputs"]))
    if not p.get("fast", True):
        c.append("--full")
    if p.get("author") is None:
        c.append("--no-author")
    elif p["author"] != credit.AUTHOR:
        c.append(f'--author "{p["author"]}"')
    if p.get("name"):
        c.append(f"--name {p['name']}")
    return " ".join(c)


def _today() -> str:
    import datetime as _dt

    return _dt.date.today().isoformat()


def latest_event(box, country=None, years_back: int = 3, min_level: str = "green", cache=None, log=print) -> dict | None:
    """The newest flood of the open databases (GDACS, DFO, Copernicus EMS, asked at run time) whose place or outline
    lies in ``box``, from ``years_back`` years ago to today; None when there is none. An event that started in the
    last 6 days is skipped (no satellite pass after it yet)."""
    import datetime as _dt

    from . import catalogue

    today = _dt.date.today()
    rows = catalogue.events(country=country, years=(today.year - years_back, today.year), bbox=list(box), min_level=min_level, cache=cache, log=log)
    rows = [r for r in rows if r["start"] <= (today - _dt.timedelta(days=6)).isoformat()]
    return max(rows, key=lambda r: (r["start"], r["end"])) if rows else None


def make(preset=None, event=None, country=None, region=None, lat=None, lon=None, radius_km=None, box=None, before=None, after=None,
         polarisation: str = "VV", method: str = "both", change_db: float = -3.0, threshold_db="auto", speckle: str = "lee", speckle_size: int = 5,
         water_months: int = 10, max_slope: float = 5.0, max_height: float | None = 20.0, min_cells: int = 8, which: str = "peak",
         route: str = "auto", project=None, theme=None, background=None, palette=None, chart=None, icon=None, boundaries="default",
         orientation: str = "landscape", title=None, outputs=("poster",), fast: bool = True, out_dir="out", name=None, author=credit.AUTHOR,
         data: str = "recorded", cache=None, log=print) -> dict:
    """A flood map of one event from Sentinel-1 radar.

    Parameters
    ----------
    preset : str, optional
        One of ``PRESETS`` (place, dates, look). Anything else you pass replaces its value.
    data : "recorded" (default for a preset: its own event and dates, for exact reproduction) or "latest" (the
        newest flood that the databases list for the preset's place, looked up when you run it; falls back to the
        recorded event, with a message, when there is none)
    event : str or dict, optional
        An event of the catalogue (``gismaps.sar.events``): its id ("GDACS:1101522", "DFO:5232", "CEMS:EMSR838") or the
        row itself. Sets the place and the two date windows unless you give them.
    country, region / lat, lon, radius_km / box : where (a point and a radius wins, then country + region, then box)
    before, after : (first date, last date)
        The window of the reference pictures (dry or normal state) and the window in which to look for the flood.
    polarisation : "VV" (default; open water is darkest in VV) or "VH" (less disturbed by wind on the water)
    method : "both" (default), "change" or "threshold" (see ``gismaps.sar.flooding.detect``)
    change_db : how much darker a cell must have become, in dB (default -3: half the power)
    threshold_db : "auto" (split-based Otsu) or a number of dB
    speckle, speckle_size : "lee", "median", "boxcar" or "none"; the window in cells
    water_months : cells with water in at least this many months of a normal year are permanent water (default 10)
    max_slope, max_height : terrain masks (degrees; metres above the nearest permanent water; None = no mask)
    min_cells : minimum mapping unit in cells (default 8)
    which : the date of the poster: "peak" (largest area), "first", "last" or "YYYY-MM-DD"
    route : "auto", "gee" or "stac"; project : the Google Cloud project id for Earth Engine
    theme, background, palette, chart, icon : the look. ``chart`` = "districts" (new water per district), "timeline"
        (per satellite pass) or "steps" (what each processing step keeps). ``palette`` is used by the multi-event map.
    boundaries : "default", "none" or levels joined by "+"
    orientation : "landscape" or "portrait"
    outputs : any of "poster", "gif", "video", "page"
    fast : True = quick (at most 1.4 million cells, 1920 x 1080 poster, 960 x 540 film); False = full size
    author : the name in "Map created by ..."; None = no such line

    Returns
    -------
    dict with the paths made (``poster``, ``gif``, ``video``, ``page``, ``json``), ``numbers``, ``command``, ``credits``,
    ``record``, and ``data`` / ``analysis`` (the arrays, for looking inside).
    """
    _args = dict(locals())
    from ..look import mapkit as MK
    from ..look import themes as T

    given = dict(country=country, region=region, lat=lat, lon=lon, radius_km=radius_km, box=box, before=before, after=after, theme=theme, chart=chart, title=title)
    story, facts, note, P = "", [], "", {}
    if data not in ("recorded", "latest"):
        raise ValueError(f'data must be "recorded" or "latest" (got {data!r})')
    data_note = None
    if preset:
        if preset not in PRESETS:
            raise ValueError(f"no preset named {preset!r}; the presets are {', '.join(PRESETS)}")
        P = PRESETS[preset]
        if data == "latest" and event is None and before is None and after is None:
            args = {k: v for k, v in _args.items()}
            new = latest_event(box or P["box"], P.get("country"), cache=cache, log=log)
            if new is not None:
                log(f"latest data: the newest flood listed for this place on {_today()} is {new['id']} ({new['start']} to {new['end']})")
                try:
                    return make(**{**args, "event": new})
                except ValueError as ex:
                    log(f"latest data: {new['id']} cannot be mapped ({ex}); falling back to the recorded event of the preset")
                    data_note = f"the newest listed flood ({new['id']}) could not be mapped: the recorded event of the preset is used"
            else:
                data_note = f"no newer flood listed for this place on {_today()}: the recorded event of the preset is used"
                log("latest data: " + data_note)
        elif data == "latest" and event is not None:
            data_note = f"latest data: the newest flood listed for this place on {_today()}"
        story, facts, note = (P.get("story", ""), P.get("facts", []), P.get("note", "")) if event is None else ("", [], "")
        placed = any(given[k] is not None for k in ("country", "region", "lat", "lon", "box"))
        for k in given:
            if given[k] is None and k in P and not (placed and k in ("country", "box", "title")) and not (event is not None and k in ("before", "after", "title")):
                given[k] = P[k]
        if not placed:
            given["country"] = None                                   # (a preset is its box; the country only names it)
    ev = None
    if event is not None:
        from . import catalogue

        ev = catalogue.get(event, cache=cache) if not isinstance(event, dict) else event
        wb, wa = catalogue.windows(ev)
        given["before"], given["after"] = given["before"] or wb, given["after"] or wa
        if all(given[k] is None for k in ("country", "region", "lat", "lon", "box")):
            given["box"] = catalogue.box_of(ev)
    country, region, lat, lon, radius_km, box, before, after, theme, chart, title = (given[k] for k in
        ("country", "region", "lat", "lon", "radius_km", "box", "before", "after", "theme", "chart", "title"))
    if before is None or after is None:
        raise ValueError("say when: after=(first date, last date) to look for the flood and before=(first, last) for the reference; or event=, or preset=")
    chart = (chart or "districts").lower()
    if chart not in CHARTS:
        raise ValueError(f"chart must be one of {', '.join(CHARTS)} (got {chart!r})")
    if orientation not in ("landscape", "portrait"):
        raise ValueError(f"orientation must be landscape or portrait (got {orientation!r})")
    if speckle not in radar.FILTERS:
        raise ValueError(f"speckle must be one of {', '.join(radar.FILTERS)} (got {speckle!r})")
    if not 1 <= int(speckle_size) <= 15 or int(speckle_size) % 2 == 0:
        raise ValueError("speckle_size must be an odd number from 1 to 15")
    if not 1 <= int(water_months) <= 12:
        raise ValueError("water_months must be between 1 and 12")
    if not 1 <= int(min_cells) <= 500:
        raise ValueError("min_cells must be between 1 and 500")
    if icon is not None:
        from ..look import icons as _icons

        if icon not in _icons.names():
            raise ValueError(f"no icon named {icon!r}; the icons are {', '.join(_icons.names())}")
    outputs = parse_outputs(outputs)
    th = T.get(theme, background=background, palette=palette)
    lay = MK.LAYOUTS[orientation]
    where = PL.locate(country, region, lat, lon, radius_km, box, aspect=lay["map"][2] / lay["map"][3], cache=cache)
    if preset and P.get("country") and not where.get("country"):
        where["country"] = P["country"]
    span = max(where["box"][2] - where["box"][0], where["box"][3] - where["box"][1])
    if span > 12:
        raise ValueError(f"the map would be {span:.0f} degrees wide: choose a region, a smaller country or a point with a radius (limit: 12 degrees)")
    log(f"place: {where['label']} ({where['kind']}); box {', '.join(f'{v:.3f}' for v in where['box'])}")
    use = pick_route(route, project, log)
    log(f"route: {'Google Earth Engine' if use == 'gee' else 'no key (Planetary Computer STAC)'}")
    d = prepare(where, before, after, polarisation, speckle, int(speckle_size), int(water_months), fast, use, project, cache=cache, log=log)
    d["water_months"] = int(water_months)
    an = analyse(d, method, float(change_db), threshold_db, max_slope, max_height, int(min_cells), which, log)
    nums = an["numbers"]
    auto_title, sub = words(where, d, an)
    title = title or auto_title
    kicker = f"Flood map from radar · {nice_date(nums['date'])}"
    creds = credits_for(d)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = name or f"sar_floods_{preset or slug(where['label'])}"
    pic = Picture(d, an, th)
    top_names = [(r["name"], None) for r in an["rows"][:10]]
    from .. import placenames as PN

    names = []
    for iso in where.get("isos") or []:
        for u in PN.units(iso, an["districts"]["level"], cache):
            rk = next((i for i, (nm, _) in enumerate(top_names) if nm == u["name"]), None)
            if rk is not None:
                names.append((u["name"], u["lat"], u["lon"], -rk))
    names.sort(key=lambda q: -q[3])
    res = dict(numbers=nums, where={k: v for k, v in where.items() if k != "shape"}, data=d, analysis=an)
    params = dict(preset=preset, event=(ev or {}).get("id") if ev else None, country=country, region=region, lat=lat, lon=lon, radius_km=where.get("radius_km"),
                  box=[round(float(v), 4) for v in box] if box is not None else None, before=list(d["windows"]["before"]), after=list(d["windows"]["after"]),
                  polarisation=d["pol"], method=method, change_db=float(change_db), threshold_db=threshold_db, speckle=speckle, speckle_size=int(speckle_size),
                  water_months=int(water_months), max_slope=max_slope, max_height=max_height, min_cells=int(min_cells), which=which, route=route, theme=th.name,
                  background=background, palette=palette, chart=chart, icon=icon, boundaries=boundaries, orientation=orientation, title=given["title"] if not preset or title != P.get("title") else None,
                  outputs=list(outputs), fast=bool(fast), author=author, name=name, data=data)
    geo = [None]

    def sheet_at(scale):
        s = SH.Sheet(where, d["grid"], th, orientation, scale, title, sub, kicker, creds, author, boundaries, names, cache=cache, log=log, geo=geo[0])
        geo[0] = s.geo
        s.static(_panels(s, d, an, pic, chart, icon))
        return s

    sh = None
    if "poster" in outputs:
        sh = sheet_at(1.0 if fast else 2.0)
        fr = sh.frame_on(sh.compose(pic.flood(an["top"], 1.0)))
        _moving(sh, fr, d, an, chart, 1.0, an["top"], icon)
        res["poster"] = fr.save(out_dir / f"{stem}.png")
        log(f"poster: {res['poster']}")
    if "video" in outputs or "gif" in outputs:
        quick = fast or "video" not in outputs          # (a GIF alone is made from the quick film: it is 640 pixels wide anyway)
        sf = 0.5 if quick else 1.0
        if sh is None or sh.scale != sf:
            sh = sheet_at(sf)
        mp4 = out_dir / f"{stem}.mp4"
        film(sh, pic, d, an, mp4, chart, icon, quick, log)
        if "gif" in outputs:
            res["gif"] = MK.gif_from(mp4, out_dir / f"{stem}.gif", max_mb=5.0, width=640, fps=8)
            log(f"gif: {res['gif']} ({res['gif'].stat().st_size / 1e6:.2f} MB)")
        if "video" in outputs:
            res["video"] = mp4
        else:
            mp4.unlink()
    if sh is None:
        sh = sheet_at(0.5)
    creds = sh.credits_
    if "page" in outputs:
        from . import web

        res["page"] = web.flood_page(out_dir / f"{stem}.html", where, d, an, th, title, sub, creds, author, sh.geo["lines"], story=story,
                                     fallback=Path(res["poster"]).name if "poster" in res else None)
        log(f"page: {res['page']} ({res['page'].stat().st_size / 1e6:.2f} MB)")
    res["credits"] = creds
    res["command"] = command(params)
    record = dict(explorer="sar_floods", title=title, subtitle=sub, story=story, note=note, facts=facts, command=res["command"], parameters=params,
                  data_version=dict(mode=data if not (data == "latest" and preset and ev is None) else "recorded (no newer event could be mapped)", run_date=_today(), radar_pictures=f"{', '.join(d['before_dates'])} (before); {', '.join(a['date'] for a in d['after'])} (after)",
                                    event=params["event"], note=data_note),
                  place=dict(label=where["label"], kind=where["kind"], box=[round(v, 5) for v in where["box"]], centre=[round(v, 5) for v in where["centre"]], countries=where.get("isos", [])),
                  data=dict(radar=dict(product="Sentinel-1 IW GRD, VV+VH" + (", Earth Engine collection COPERNICUS/S1_GRD (sigma nought)" if d["route"] == "gee" else
                                                ", radiometrically terrain corrected (gamma nought), Planetary Computer collection sentinel-1-rtc"),
                                       route=d["route"], track=d["track"], orbit=d["orbit"], polarisation=d["pol"], before_passes=d["before_dates"],
                                       after_passes=[a["date"] for a in d["after"]], satellites=sorted({a["platform"] for a in d["after"]}),
                                       licence="Copernicus Sentinel data: free, full and open; credit \"Contains modified Copernicus Sentinel data <year>\""),
                            permanent_water=dict(product="JRC Global Surface Water v1.4, seasonality 2021", licence="free with credit \"Source: EC JRC/Google\"", cite="Pekel et al. (2016), Nature 540, 418-422"),
                            heights=dict(product="Copernicus DEM GLO-30 (GLO-90 on coarse grids)", licence="free with the Copernicus DEM credit line"),
                            boundaries=sh.geo["credits"]),
                  method=an["steps"],
                  numbers={k: (round(v, 3) if isinstance(v, float) else v) for k, v in nums.items()},
                  how_counted=(f"Cells of {d['grid']['cell_m']:g} m inside the outline; the area of a cell from its latitude. New water = cells that pass every step of the method "
                               "on that date; it includes seasonal water that was not in the reference pictures. A radar count is an indication, not a survey."),
                  credits=creds, author=credit.author_line(author), files={k: Path(res[k]).name for k in ("poster", "gif", "video", "page") if k in res})
    res["json"] = out_dir / f"{stem}.json"
    res["json"].write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    res["record"] = record
    return res


def code(**choices) -> str:
    """The Python that makes the map of these choices (for showing in a notebook)."""
    keep = {k: v for k, v in choices.items() if v not in (None, "", False) or k == "author"}
    rows = [f"    {k}={v!r}," for k, v in keep.items()]
    return "from gismaps.sar import floods\n\nmade = floods.make(\n" + "\n".join(rows) + "\n)\nprint(made[\"command\"])"
