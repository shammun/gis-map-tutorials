"""python -m gismaps.landcover {list,years,map,change} ...

    python -m gismaps.landcover list
    python -m gismaps.landcover years --source esri --country Bangladesh
    python -m gismaps.landcover map --preset bangladesh
    python -m gismaps.landcover map --country Kenya --source worldcover --years 2021 --theme paper_atlas
    python -m gismaps.landcover change --preset dhaka --outputs slider,slider_poster,pair,multiples,page --full
    python -m gismaps.landcover change --lat 30.05 --lon 31.25 --radius-km 30 --source esri --years 2017,latest --focus Built-up
"""
from __future__ import annotations

import argparse
import json
import sys

from .. import credit as CR


def _box(text):
    v = [float(x) for x in str(text).split(",")]
    if len(v) != 4:
        raise argparse.ArgumentTypeError("box must be west,south,east,north")
    return tuple(v)


def main(argv=None):
    from . import explore as E
    from . import sources as S

    ap = argparse.ArgumentParser(prog="python -m gismaps.landcover", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="the presets and the products")
    y = sub.add_parser("years", help="the years a product has over a place (asked now)")
    for p in (y,):
        p.add_argument("--source", default="esri", choices=list(S.SOURCES))
        p.add_argument("--route", default="auto")
    for name in ("map", "change"):
        p = sub.add_parser(name, help="one year" if name == "map" else "two or more years")
        p.add_argument("--preset", choices=list(E.PRESETS))
        p.add_argument("--source", choices=list(S.SOURCES))
        p.add_argument("--years", help='"latest", 2021, "2017-latest", "2001-latest/3", "2017,2020,latest"')
        p.add_argument("--focus", help="the class whose change is the big number (Built-up, Crops, Trees ...)")
        p.add_argument("--theme")
        p.add_argument("--background")
        p.add_argument("--palette")
        p.add_argument("--orientation", default="landscape", choices=["landscape", "portrait"])
        p.add_argument("--divider", default="vertical", choices=["vertical", "diagonal"])
        p.add_argument("--outputs", help="map: poster,page; change: slider,slider_poster,pair,multiples,timelapse,page")
        p.add_argument("--view", choices=["slider", "timelapse"], help="change: timelapse = the year-by-year film only")
        p.add_argument("--film-seconds", type=float, help="length of the film (the sweep / years are timed to fit)")
        p.add_argument("--route", default="auto", choices=["auto", "gee", "stac"])
        p.add_argument("--cell-m", type=float)
        p.add_argument("--title")
        p.add_argument("--full", action="store_true", help="full size (3840 x 2160 posters, 1920 x 1080 film at 30 fps)")
        p.add_argument("--out-dir", default="out")
        p.add_argument("--name")
        p.add_argument("--cache")
        CR.add_arguments(p)
    for p in [y] + [sub.choices["map"], sub.choices["change"]]:
        p.add_argument("--country")
        p.add_argument("--region")
        p.add_argument("--lat", type=float)
        p.add_argument("--lon", type=float)
        p.add_argument("--radius-km", type=float)
        p.add_argument("--box", type=_box)
    a = ap.parse_args(argv)
    if a.cmd == "list":
        print("presets:")
        for k, v in E.PRESETS.items():
            print(f"  {k:<14} {v['kind']:<7} {v['source']:<12} {v['years']:<15} {v['label']}")
        print("products:")
        for k, v in S.SOURCES.items():
            routes = "/".join(r for r in ("gee", "stac") if r in v)
            print(f"  {k:<13} {v['title']} ({v['cell_m']} m, from {v['first']}; routes {routes}; {v['licence']})")
        return 0
    if a.cmd == "years":
        from .. import compare as C

        where = C.locate(country=a.country, region=a.region, lat=a.lat, lon=a.lon, radius_km=a.radius_km, box=a.box)
        print(json.dumps(S.years(a.source, where["box"], a.route), indent=None))
        return 0
    try:
        made = E.make(preset=a.preset, kind=a.cmd, country=a.country, region=a.region, lat=a.lat, lon=a.lon, radius_km=a.radius_km, box=a.box, source=a.source,
                      years=a.years, focus=a.focus, theme=a.theme, background=a.background, palette=a.palette, orientation=a.orientation, divider=a.divider,
                      outputs=a.outputs, fast=not a.full, route=a.route, cell_m=a.cell_m, title=a.title, author=CR.from_args(a), out_dir=a.out_dir, name=a.name,
                      cache=a.cache, view=getattr(a, 'view', None), film_seconds=getattr(a, 'film_seconds', None))
    except (ValueError, RuntimeError) as e:
        print(f"stopped: {e}", file=sys.stderr)
        return 2
    for k, v in made.items():
        if k != "numbers":
            print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
