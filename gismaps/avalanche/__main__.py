"""Command line of gismaps.avalanche: ``python -m gismaps.avalanche list | make | frames | bundle``."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .. import credit as _credit


def _pair(text):
    a, b = str(text).replace(";", ",").split(",")[:2]
    return float(a), float(b)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m gismaps.avalanche", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="the presets")
    mk = sub.add_parser("make", help="make the poster, the film, the GIF and the layer page")
    mk.add_argument("--preset", default=None)
    mk.add_argument("--place", default=None, help="a mountain by name")
    mk.add_argument("--lat", type=float, default=None)
    mk.add_argument("--lon", type=float, default=None)
    mk.add_argument("--date", default=None, help="the day of the event, YYYY-MM-DD")
    mk.add_argument("--days-before", type=int, default=5)
    mk.add_argument("--days-after", type=int, default=1)
    mk.add_argument("--point", default=None, help="lat,lon of a place of interest below the mountain")
    mk.add_argument("--point-label", default="")
    mk.add_argument("--box-km", default="30,24", help="east-west,north-south size of the 3-D box")
    mk.add_argument("--layers", default="terrain,precip,snow,slope,satellite,labels")
    mk.add_argument("--s2-dates", default="", help="before,after: days (YYYY-MM-DD) whose nearest Sentinel-2 scenes are used")
    mk.add_argument("--orientation", default="landscape", choices=["landscape", "portrait"])
    mk.add_argument("--scenes", default="", help="a shorter cut: only these scenes, e.g. mountain,storm,slope")
    mk.add_argument("--theme", default=None, help="a look of gismaps.look.themes (default: nordic_light)")
    mk.add_argument("--background", default=None, help="kind of ground: flat, gradient, paper, grid, halftone, wash, vignette, stars")
    mk.add_argument("--palette", default=None, help="colours of the rain and snow layers: a palette of the look kit (sea, mako, viridis, ...)")
    mk.add_argument("--chart", default=None, choices=["bars", "timeline", "area_stack"], help="the chart of the storm scene")
    mk.add_argument("--vertical", type=float, default=None)
    mk.add_argument("--tz", type=float, default=0.0, help="local time = UTC + this many hours")
    mk.add_argument("--tz-name", default="UTC")
    mk.add_argument("--outputs", default="poster")
    mk.add_argument("--size", default="FAST", choices=["FAST", "FULL"])
    mk.add_argument("--out", default="out")
    mk.add_argument("--source", default="auto", choices=["auto", "live", "shipped"])
    mk.add_argument("--workers", type=int, default=1)
    _credit.add_arguments(mk)
    fr = sub.add_parser("frames", help="(used by make) write some frames of a film as pictures")
    fr.add_argument("--spec", required=True)
    fr.add_argument("--size", default="FAST")
    fr.add_argument("--range", nargs=2, type=int, default=None)
    fr.add_argument("--ranges", default=None)
    fr.add_argument("--dir", required=True)
    fr.add_argument("--layers", default="terrain,precip,snow,slope,satellite,labels")
    fr.add_argument("--orientation", default="landscape")
    fr.add_argument("--scenes", default="")
    _credit.add_arguments(fr)
    bd = sub.add_parser("bundle", help="write the reduced inputs of a preset (data/avalanche/<preset>.npz) from the work folder")
    bd.add_argument("--preset", required=True)
    bd.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "list":
        from . import presets as PR

        for k in PR.names():
            p = PR.PRESETS[k]
            print(f"{k:16s} {p['name']}, {p['country']} · {p['event_day']} · {p['theme']}")
        return 0
    if a.cmd == "make":
        from .make import make_avalanche

        made = make_avalanche(place=a.place, preset=a.preset, lat=a.lat, lon=a.lon, event_day=a.date, point=_pair(a.point) if a.point else None,
                              point_label=a.point_label, days_before=a.days_before, days_after=a.days_after, box_km=_pair(a.box_km),
                              layers=tuple(a.layers.split(",")), theme=a.theme, vertical=a.vertical, tz_hours=a.tz, tz_name=a.tz_name,
                              outputs=tuple(o for o in a.outputs.split(",") if o), mode=a.size, out_dir=a.out, author=_credit.from_args(a),
                              source=a.source, workers=a.workers, s2_dates=tuple(a.s2_dates.split(",")) if a.s2_dates else (),
                              orientation=a.orientation, background=a.background, palette=a.palette, chart=a.chart,
                              scenes=tuple(a.scenes.split(",")) if a.scenes else None)
        print("to make this again:", made["command"])
        return 0
    if a.cmd == "frames":
        from .film import Movie
        from .make import SIZES, render_frames
        from .project import Project, Spec

        d = json.loads(Path(a.spec).read_text(encoding="utf-8"))
        d["point"] = tuple(d["point"]) if d.get("point") else None
        key = d.pop("key")
        spec = Spec(**{k: (tuple(v) if isinstance(v, list) and k in ("box_km", "labels", "s2_ids", "s2_dates") else v) for k, v in d.items()})
        spec.key = key
        P = Project(spec, fast=a.size == "FAST", layers=tuple(a.layers.split(",")), log=lambda *_: None)
        cfg = dict(SIZES[a.size])
        if a.orientation == "portrait":
            cfg["size"] = cfg["size"][::-1]
        mv = Movie(P, cfg["size"], cfg["fps"], cfg["ss"], _credit.from_args(a), scenes=tuple(a.scenes.split(",")) if a.scenes else None)
        ranges = json.loads(Path(a.ranges).read_text(encoding="utf-8")) if a.ranges else [a.range]
        for lo, hi in ranges:
            render_frames(mv, int(lo), int(hi), Path(a.dir))
        return 0
    if a.cmd == "bundle":
        from .bundle import write_bundle

        print(write_bundle(a.preset, Path(a.out)))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
