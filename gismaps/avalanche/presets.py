"""gismaps.avalanche.presets: events whose film is in the gallery, with their facts and the sources of every fact.

A preset fixes every choice (place, dates, box, look, the two Sentinel-2 scenes), so the same command makes the same
film again. The facts are quoted from news reports and are printed with their sources; nothing here is estimated.
"""
from __future__ import annotations

from .project import Spec

PRESETS = {
    "himlung_2026": dict(
        name="Himlung Himal", lat=28.7723, lon=84.4218, elevation=7126.0, country="Nepal",
        point=(28.7713, 84.3389), point_label="Himlung base camp",
        event_day="2026-09-27", days_before=5, days_after=1, box_km=(30.0, 24.0),
        theme="nordic_light", vertical=1.0, tz_hours=5.75, tz_name="Nepal time",
        key="himlung_2026",
        title="Himlung Himal, Nepal",
        subtitle="The avalanche at base camp, 27 September 2026 · mapped from open data",
        s2_ids=("S2C_45RTM_20260812_0_L2A", "S2C_45RTM_20261001_0_L2A"),
        facts=dict(
            headline="Himlung Himal base camp, 27 September 2026",
            lines=[
                "An avalanche buried the base camp of Himlung Himal (7,126 m), Manang district, early on Sunday 27 September 2026, "
                "after days of heavy rain and snowfall. One report dates it 26 September.",
                "Sixteen Nepali expedition workers were buried: mountain guides, kitchen and support staff preparing camps and ropes "
                "for the autumn season. Foreign climbers had not yet arrived.",
                "Fifteen bodies were recovered by 1 October. One worker was still missing in the latest reports found.",
                "Rescuers of the Nepal National Mountain Guide Association dug through more than four metres of snow.",
            ],
            remembrance="In memory of the fifteen who died and the one still missing.",
            sources=["The Kathmandu Post, 28 Sep and 1 Oct 2026", "The Himalayan Times, 1 Oct 2026", "Associated Press, 28 Sep 2026",
                     "Al Jazeera with AFP and Reuters, 2 Oct 2026"],
            source_links=[
                ["The Kathmandu Post, 1 Oct 2026", "https://kathmandupost.com/gandaki-province/2026/10/01/eight-more-bodies-recovered-from-himlung-avalanche-as-death-toll-reaches-15"],
                ["The Kathmandu Post, 28 Sep 2026", "https://kathmandupost.com/national/2026/09/28/rescuers-search-for-14-missing-after-himlung-avalanche"],
                ["The Himalayan Times, 1 Oct 2026", "https://thehimalayantimes.com/nepal/update-himlung-avalanche-death-toll-rises-to-15-one-person-still-missing"],
                ["Associated Press, 28 Sep 2026", "https://ny1.com/nyc/all-boroughs/ap-top-news/2026/09/28/rescue-teams-search-nepal-mountain-for-12-swept-by-avalanche"],
                ["Al Jazeera with AFP and Reuters, 2 Oct 2026", "https://www.aljazeera.com/news/2026/10/2/nepal-avalanche-kills-at-least-15-expedition-workers"],
            ],
            position_note="The camp's position is the point named \"Himlung Base Camp\" in OpenStreetMap; the reports give no coordinates.",
        ),
    ),
}


def names() -> list[str]:
    return sorted(PRESETS)


def spec(name: str, **changes) -> Spec:
    """The ``Spec`` of a preset, with any field changed (``theme="ink_wash"`` ...)."""
    if name not in PRESETS:
        raise ValueError(f"no preset called {name!r}: choose one of {', '.join(names())}")
    d = dict(PRESETS[name])
    d.update({k: v for k, v in changes.items() if v is not None})
    return Spec(**d)
