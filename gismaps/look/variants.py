"""gismaps.look.variants: ready-made designs. Each is one explorer, one theme, one chart and one icon that fit the subject.

    from gismaps.look import variants
    variants.names()
    made = variants.make("whales_ocean_deep", outputs=("poster", "gif", "video"), fast=True, out_dir="out")

    python -m gismaps.look list
    python -m gismaps.look make --variant bay_of_bengal_paper_atlas --outputs poster,gif,video --full

A variant is only a set of choices for ``gismaps.studio.studio``: ``variants.choices(name)`` gives them, so any of
them can be changed (another theme, another chart, another sea).
"""
from __future__ import annotations

VARIANTS = {
    "whales_ocean_deep": dict(
        explorer="animals", dataset="humpback_whales", theme="ocean_deep", chart="year_clock", icon="whale",
        title="Where the humpbacks go",
        why="Whales belong in deep water: a navy ground that darkens with depth, tracks in sea-light, a whale riding each head, "
            "and a month clock because a migration is a thing of the season."),
    "ospreys_tropical": dict(
        explorer="animals", dataset="ospreys", theme="tropical", chart="ridgeline", icon="bird",
        title="The ospreys' flyway",
        why="The birds fly from North America to the tropics: lagoon colours, a bird on every head, and a ridgeline of latitude by "
            "season that shows the whole population sliding south and back."),
    "bay_of_bengal_paper_atlas": dict(
        explorer="cyclones", area="bay_of_bengal", years="1980-2025", theme="paper_atlas", chart="ridgeline", icon="cyclone_nh",
        title="Storms of the Bay of Bengal",
        why="Forty-five years of storms read like an old atlas plate: cream paper, sepia ink, water lines along the coast, and the "
            "cyclone symbol turning anticlockwise as it should north of the Equator. The ridgeline shows the two seasons, decade by decade."),
    "amphan_blueprint": dict(
        explorer="storm", name="Amphan", year=2020, theme="blueprint", chart="gauge", icon="cyclone_nh",
        title="Cyclone Amphan, 2020",
        why="One storm as an engineer's drawing: white line work on blue, the track drawn from first position to landfall, and an arc "
            "meter that climbs with the wind."),
    "freddy_ocean_deep": dict(
        explorer="storm", name="Freddy", year=2023, theme="ocean_deep", background="vignette", palette="ember", chart="timeline",
        icon="cyclone_sh", title="Cyclone Freddy, 2023",
        why="A storm of the Southern Hemisphere, so the symbol turns clockwise. The ocean theme with two parts replaced (a vignette "
            "ground, ember colours for the wind) shows how a bundle can be changed; the timeline shows its five weeks of life."),
    "bangladesh_risograph": dict(
        explorer="population", country="BGD", years="1975-2030", theme="risograph", chart="bump", icon="building",
        title="Bangladesh fills up",
        why="Population as a two-ink print: flat spot colours slightly out of register, bold condensed type, and a bump chart in "
            "which the cities overtake each other."),
    "electricity_mono_newspaper": dict(
        explorer="economy", indicator="electricity", region="africa", years="2000-2023", theme="mono_newspaper", chart="dumbbell",
        title="People with electricity: Africa",
        why="An economic indicator as a newspaper graphic: newsprint, black ink, grey steps instead of colour, and a dumbbell chart "
            "of then and now for the countries that moved most and least."),
    "vortex_ink_wash": dict(
        explorer="vortex", winter=2020, theme="ink_wash", chart="horizon",
        title="The polar vortex, winter 2020/21",
        why="The stratosphere as an ink painting: soft washes for temperature (blue for the coldest air, orange for the warmest), one red brush line for the edge of the vortex, and a "
            "horizon chart in which the red band is the wind reversal of a sudden warming."),
    "quakes_night_satellite": dict(
        explorer="quakes", region="world", years="1960-2025", min_mag=6.0, theme="night_satellite", chart="beeswarm", icon="earthquake",
        title="Where the Earth quakes",
        why="Earthquakes as lights on a night-side Earth: each appears on its day with a spreading ring, and the beeswarm keeps every "
            "magnitude-7 earthquake visible as its own dot."),
    "dhaka_air_pastel_morning": dict(
        explorer="air", years="2018-2022", theme="pastel_morning", chart="rose", icon="wind",
        title="Where Dhaka's monsoon air comes from",
        why="Moving air in the colours of early morning: hundreds of thin paths drawing towards the city, and a direction rose that "
            "fills up from the south-west as they arrive."),
    "jamuna_sand_terracotta": dict(
        explorer="river", years="2019-2026", theme="sand_terracotta", chart="area_stack", icon="river",
        title="The Jamuna never stays put",
        why="A sand-bed river in sand and clay: this year's water beside the count of years each place was wet, and a stacked chart "
            "that separates water that stayed from water that is new."),
    "ciaran_chalkboard": dict(
        explorer="pressure", hours="0-47", theme="chalkboard", chart="timeline", icon="cyclone_nh",
        title="Storm Ciarán crosses north-west Europe",
        why="A weather chart on a blackboard: isobars as chalk lines, the path of the low drawing as it moves, and the central "
            "pressure falling on the timeline."),
    "sea_ice_nordic_light": dict(
        explorer="sea_ice", month=9, years="1979-2025", theme="nordic_light", chart="calendar", icon="snowflake",
        title="Arctic sea ice, every September",
        why="Ice in cool white and slate with one red line, the ice edge of 1979, that the ice pulls away from. The calendar of "
            "every month of every year shows the season and the long decline in one grid."),
}


#: the short name of each design's map (its data), for file names: ``explore_<explorer>_<preset>_<theme>``
PRESET = {"whales_ocean_deep": "whales", "ospreys_tropical": "ospreys", "bay_of_bengal_paper_atlas": "bay_of_bengal",
          "amphan_blueprint": "amphan", "freddy_ocean_deep": "freddy", "bangladesh_risograph": "bangladesh",
          "electricity_mono_newspaper": "electricity", "vortex_ink_wash": "vortex", "quakes_night_satellite": "quakes",
          "dhaka_air_pastel_morning": "dhaka_air", "jamuna_sand_terracotta": "jamuna", "ciaran_chalkboard": "ciaran",
          "sea_ice_nordic_light": "sea_ice"}

#: other looks of the SAME map: for each design, a few more sets of look choices (theme, and sometimes another chart)
LOOKS = {
    "whales_ocean_deep": [dict(theme="paper_atlas", chart="ridgeline"), dict(theme="night_satellite"), dict(theme="nordic_light", chart="rose")],
    "ospreys_tropical": [dict(theme="paper_atlas"), dict(theme="sand_terracotta", chart="year_clock"), dict(theme="classic_dark", chart="rose")],
    "bay_of_bengal_paper_atlas": [dict(theme="blueprint", chart="waffle"), dict(theme="night_satellite", chart="year_clock"),
                                  dict(theme="nordic_light", chart="calendar")],
    "amphan_blueprint": [dict(theme="paper_atlas", chart="timeline"), dict(theme="tropical"), dict(theme="chalkboard", chart="timeline")],
    "freddy_ocean_deep": [dict(theme="sand_terracotta"), dict(theme="paper_atlas", chart="gauge"), dict(theme="night_satellite")],
    "bangladesh_risograph": [dict(theme="pastel_morning", chart="slope"), dict(theme="ocean_deep", chart="sparklines"),
                             dict(theme="sand_terracotta")],
    "electricity_mono_newspaper": [dict(theme="sand_terracotta", chart="slope"), dict(theme="nordic_light"), dict(theme="ocean_deep", chart="bump")],
    "vortex_ink_wash": [dict(theme="nordic_light", chart="timeline"), dict(theme="classic_dark"), dict(theme="pastel_morning", chart="gauge")],
    "quakes_night_satellite": [dict(theme="paper_atlas", chart="timeline"), dict(theme="blueprint", chart="waffle"),
                               dict(theme="mono_newspaper", chart="calendar")],
    "dhaka_air_pastel_morning": [dict(theme="paper_atlas"), dict(theme="ocean_deep", chart="ridgeline"), dict(theme="nordic_light")],
    "jamuna_sand_terracotta": [dict(theme="nordic_light"), dict(theme="blueprint", chart="timeline"), dict(theme="paper_atlas", chart="sparklines")],
    "ciaran_chalkboard": [dict(theme="blueprint"), dict(theme="nordic_light", chart="gauge"), dict(theme="paper_atlas")],
    "sea_ice_nordic_light": [dict(theme="paper_atlas"), dict(theme="ink_wash", chart="timeline"), dict(theme="ocean_deep")],
}
# more looks (rule 2026-11-20): at least five other looks per map, two light, two dark, one bold
LOOKS['whales_ocean_deep'] += [dict(theme='classic_dark'), dict(theme='risograph')]
LOOKS['ospreys_tropical'] += [dict(theme='night_satellite'), dict(theme='blueprint')]
LOOKS['bay_of_bengal_paper_atlas'] += [dict(theme='ocean_deep'), dict(theme='pastel_morning')]
LOOKS['amphan_blueprint'] += [dict(theme='ocean_deep'), dict(theme='night_satellite'), dict(theme='nordic_light')]
LOOKS['freddy_ocean_deep'] += [dict(theme='classic_dark'), dict(theme='risograph')]
LOOKS['bangladesh_risograph'] += [dict(theme='night_satellite'), dict(theme='blueprint')]
LOOKS['electricity_mono_newspaper'] += [dict(theme='classic_dark'), dict(theme='risograph')]
LOOKS['vortex_ink_wash'] += [dict(theme='ocean_deep'), dict(theme='chalkboard')]
LOOKS['quakes_night_satellite'] += [dict(theme='classic_dark'), dict(theme='ocean_deep'), dict(theme='nordic_light')]
LOOKS['dhaka_air_pastel_morning'] += [dict(theme='night_satellite'), dict(theme='risograph')]
LOOKS['jamuna_sand_terracotta'] += [dict(theme='ocean_deep'), dict(theme='classic_dark')]
LOOKS['ciaran_chalkboard'] += [dict(theme='classic_dark'), dict(theme='night_satellite')]
LOOKS['sea_ice_nordic_light'] += [dict(theme='pastel_morning'), dict(theme='risograph')]
_LOOK_WORDS = ("theme", "background", "palette", "chart", "icon")


def names() -> list[str]:
    """The names of the ready-made designs."""
    return list(VARIANTS)


def looks(name: str) -> list[dict]:
    """Every ready-made look of one design's map: the design's own first, then the others.

    Returns
    -------
    list of dict
        Each ``{"key": theme name, "default": bool, "theme", "chart", "icon", "background", "palette"}``: the full
        look choices, ready to be given to ``make(name, **look)`` or ``gismaps.studio.studio``.
    """
    base = choices(name)
    own = {k: base.get(k, "theme" if k in ("background", "palette") else "auto") for k in _LOOK_WORDS}
    out = [dict(key=own["theme"], default=True, **own)]
    for extra in LOOKS.get(name, []):
        out.append(dict(key=extra["theme"], default=False, **{**own, "background": "theme", "palette": "theme", **extra}))
    return out


def look(name: str, key: str) -> dict:
    """The look choices of one ready-made look of a design (``key``: its theme name), without the bookkeeping."""
    for q in looks(name):
        if q["key"] == key:
            return {k: v for k, v in q.items() if k in _LOOK_WORDS and v not in ("theme",)} | {"theme": q["theme"]}
    raise ValueError(f"{name} has no ready-made look {key!r}; it has {', '.join(q['key'] for q in looks(name))}")


def choices(name: str) -> dict:
    """The choices of a design, ready for ``gismaps.studio.studio(**choices)``."""
    if name not in VARIANTS:
        raise ValueError(f"no design named {name!r}; there are {', '.join(VARIANTS)}")
    return {k: v for k, v in VARIANTS[name].items() if k not in ("why", "title")}


def make(name: str, outputs=("poster",), fast: bool = True, out_dir="out", stem: str | None = None, log=print, workers: int = 1,
         look: str | None = None, **changes) -> dict:
    """Make a ready-made design (poster, GIF, film).

    Parameters
    ----------
    name : str
        One of ``names()``.
    outputs : sequence of str
        Any of "poster", "gif", "video".
    fast : bool
        True: quick small versions; False: full size.
    out_dir, stem : where the files go and their name without ending (default ``look_<name>``)
    look : str, optional
        One of the other ready-made looks of this map (``looks(name)``), by its theme name: the same map, another look.
    **changes
        Any choice to replace (``theme="paper_atlas"``, ``chart="waffle"``, ``author=None`` ...).

    Returns
    -------
    dict
        As ``gismaps.studio.studio``.
    """
    from . import studio

    ch = choices(name)
    if look:
        ch = {k: v for k, v in ch.items() if k not in _LOOK_WORDS} | globals()["look"](name, look)
        stem = stem or f"look_{name}__{look}"
    ch = {**ch, **changes}
    return studio.studio(outputs=outputs, fast=fast, out_dir=out_dir, stem=stem or f"look_{name}", log=log, workers=workers, **ch)
