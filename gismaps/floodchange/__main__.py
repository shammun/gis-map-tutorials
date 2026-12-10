"""python -m gismaps.floodchange [--preset NAME | --event ID | --country C [--region R] | --lat --lon --radius-km | --box w,s,e,n]
                               [--before A:B --after A:B] [--method s1|s2] [--outputs slider,slider_poster,pair,page] [--full]

    python -m gismaps.floodchange --list
    python -m gismaps.floodchange --preset sylhet_2022
    python -m gismaps.floodchange --preset valencia_2024 --theme paper_atlas --outputs slider_poster,pair
    python -m gismaps.floodchange --lat 32.75 --lon 22.64 --radius-km 6 --method s2 --before 2023-08-20:2023-09-09 --after 2023-09-12:2023-09-30
"""
from __future__ import annotations

import argparse
import sys

from .. import credit as CR


def main(argv=None):
    from . import explore as E

    ap = argparse.ArgumentParser(prog="python -m gismaps.floodchange", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="the presets")
    ap.add_argument("--preset", choices=list(E.PRESETS))
    ap.add_argument("--method", choices=["s1", "s2"])
    ap.add_argument("--event", help="an id of the flood catalogue (python -m gismaps.sar events --country ...)")
    ap.add_argument("--country")
    ap.add_argument("--region")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--radius-km", type=float)
    ap.add_argument("--box", type=lambda t: tuple(float(v) for v in t.split(",")))
    ap.add_argument("--before")
    ap.add_argument("--after")
    ap.add_argument("--theme")
    ap.add_argument("--background")
    ap.add_argument("--palette")
    ap.add_argument("--view", choices=["true", "false"])
    ap.add_argument("--water-index", choices=["mndwi", "ndwi"])
    ap.add_argument("--target", choices=["water", "mud"], help="s2: new standing water (default) or ground scoured / buried in mud (flash floods)")
    ap.add_argument("--prefer", choices=["clear", "first"], help="s2: the clearest date after the event, or the first date at least 70 %% clear")
    ap.add_argument("--orientation", default="landscape", choices=["landscape", "portrait"])
    ap.add_argument("--divider", default="vertical", choices=["vertical", "diagonal"])
    ap.add_argument("--outputs", default="slider,slider_poster,pair,page")
    ap.add_argument("--route", default="auto", choices=["auto", "gee", "stac"])
    ap.add_argument("--title")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--out-dir", default="out")
    ap.add_argument("--name")
    ap.add_argument("--cache")
    CR.add_arguments(ap)
    a = ap.parse_args(argv)
    if a.list:
        for k in E.PRESETS:
            P = E.preset_choices(k)
            print(f"  {k:<15} {P['method']}  {P.get('label', '')}  before {P['before'][0]}..{P['before'][1]}  after {P['after'][0]}..{P['after'][1]}")
        return 0
    try:
        made = E.make(preset=a.preset, method=a.method, event=a.event, country=a.country, region=a.region, lat=a.lat, lon=a.lon, radius_km=a.radius_km,
                      box=a.box, before=a.before, after=a.after, theme=a.theme, background=a.background, palette=a.palette, view=a.view,
                      water_index=a.water_index, orientation=a.orientation, divider=a.divider, outputs=a.outputs, fast=not a.full, route=a.route,
                      title=a.title, author=CR.from_args(a), out_dir=a.out_dir, name=a.name, cache=a.cache,
                      **{k: v for k, v in (("target", a.target), ("prefer", a.prefer)) if v})
    except (ValueError, RuntimeError) as e:
        print(f"stopped: {e}", file=sys.stderr)
        return 2
    for k, v in made.items():
        if k != "numbers":
            print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
