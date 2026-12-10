"""The command line of the radar explorers.

    python -m gismaps.sar list
    python -m gismaps.sar events --country Bangladesh --years 2022-2024
    python -m gismaps.sar floods --preset sylhet_2022 --outputs poster,gif,video,page
    python -m gismaps.sar floods --country Bangladesh --region Sunamganj --event DFO:5232
    python -m gismaps.sar summary --country Bangladesh --region Sylhet --years 2020-2024 --events all
    python -m gismaps.sar motion --preset mexico_city --outputs poster,gif,video
    python -m gismaps.sar ships --preset singapore --outputs poster,gif,video
"""
from __future__ import annotations

import argparse
import sys

from .. import credit


def _where(p):
    p.add_argument("--preset")
    p.add_argument("--country")
    p.add_argument("--region")
    p.add_argument("--lat", type=float)
    p.add_argument("--lon", type=float)
    p.add_argument("--radius-km", type=float)
    p.add_argument("--box", help="west,south,east,north")


def _look(p, charts):
    p.add_argument("--theme")
    p.add_argument("--background")
    p.add_argument("--palette")
    p.add_argument("--chart", choices=charts)
    p.add_argument("--icon")
    p.add_argument("--boundaries", default="default")
    p.add_argument("--orientation", default="landscape", choices=("landscape", "portrait"))
    p.add_argument("--title")
    p.add_argument("--outputs", default="poster")
    p.add_argument("--full", action="store_true", help="full size (3840 x 2160 poster, 1920 x 1080 film)")
    p.add_argument("--out-dir", default="out")
    p.add_argument("--name")
    p.add_argument("--cache")
    p.add_argument("--data", default="recorded", choices=("recorded", "latest"), help="with --preset: its recorded dates (default) or the newest data, looked up now")
    credit.add_arguments(p)


def _common(a) -> dict:
    kw = dict(preset=a.preset, country=a.country, region=a.region, lat=a.lat, lon=a.lon, radius_km=a.radius_km, box=[float(v) for v in a.box.split(",")] if a.box else None,
              theme=a.theme, background=a.background, palette=a.palette, chart=a.chart, icon=a.icon, boundaries=a.boundaries, orientation=a.orientation, title=a.title,
              outputs=a.outputs, fast=not a.full, out_dir=a.out_dir, name=a.name, cache=a.cache, author=credit.from_args(a), data=a.data)
    return kw


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m gismaps.sar", description="Maps from radar satellites: floods, ground motion, ships.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="the presets of every radar explorer")

    e = sub.add_parser("events", help="flood events from the open databases")
    e.add_argument("--country")
    e.add_argument("--years", help="2022, 2020-2024, or two dates joined by a colon")
    e.add_argument("--box", help="west,south,east,north")
    e.add_argument("--sources", default="gdacs,dfo,cems")
    e.add_argument("--min-level", default="green", choices=("green", "orange", "red"))
    e.add_argument("--cache")

    f = sub.add_parser("floods", help="a flood map of one event")
    _where(f)
    f.add_argument("--event", help="an id of the catalogue, e.g. DFO:5232")
    f.add_argument("--before", help="first:last date of the reference pictures")
    f.add_argument("--after", help="first:last date to look for the flood")
    f.add_argument("--polarisation", default="VV", choices=("VV", "VH"))
    f.add_argument("--method", default="both", choices=("both", "change", "threshold"))
    f.add_argument("--change-db", type=float, default=-3.0)
    f.add_argument("--threshold-db", default="auto")
    f.add_argument("--speckle", default="lee", choices=("lee", "median", "boxcar", "none"))
    f.add_argument("--speckle-size", type=int, default=5)
    f.add_argument("--water-months", type=int, default=10)
    f.add_argument("--max-slope", type=float, default=5.0)
    f.add_argument("--max-height", type=float, default=20.0)
    f.add_argument("--min-cells", type=int, default=8)
    f.add_argument("--which", default="peak")
    f.add_argument("--route", default="auto", choices=("auto", "gee", "stac"))
    f.add_argument("--project", help="Google Cloud project id for Earth Engine (or set GOOGLE_CLOUD_PROJECT)")
    _look(f, ("districts", "timeline", "steps"))

    s = sub.add_parser("summary", help="how often each place flooded over several events")
    _where(s)
    s.add_argument("--years")
    s.add_argument("--events", default="all", help="all, or ids joined by commas (DFO:5232,GDACS:1102847)")
    s.add_argument("--min-level", default="green", choices=("green", "orange", "red"))
    s.add_argument("--most", type=int, default=8, help="at most this many events (the largest first)")
    s.add_argument("--polarisation", default="VV", choices=("VV", "VH"))
    s.add_argument("--route", default="auto", choices=("auto", "gee", "stac"))
    s.add_argument("--project")
    _look(s, ("events", "districts"))

    m = sub.add_parser("motion", help="ground motion from radar interferometry")
    _where(m)
    m.add_argument("--source", choices=("licsar", "iran"))
    m.add_argument("--frame", help="a LiCSAR frame id, e.g. 143D_07132_131313")
    m.add_argument("--years")
    m.add_argument("--pairs", type=int)
    m.add_argument("--points", help="name:lat:lon;name:lat:lon")
    m.add_argument("--vmax", type=float, help="the end of the colour scale in mm per year")
    _look(m, ("series", "profile"))

    h = sub.add_parser("ships", help="ships at sea from one Sentinel-1 picture")
    _where(h)
    h.add_argument("--date", help="a date, or first:last (the latest picture in the window is used)")
    h.add_argument("--passes", type=int, default=1, help="1 = the picture alone; 2 to 6 = also the passes before it, to tell what stays in place")
    h.add_argument("--k", type=float, default=5.0, help="how many spreads brighter than the sea a ship must be")
    h.add_argument("--polarisation", default="VV", choices=("VV", "VH"))
    h.add_argument("--route", default="auto", choices=("auto", "gee", "stac"))
    h.add_argument("--project")
    _look(h, ("sizes", "dates"))

    a = ap.parse_args(argv)
    if a.cmd == "list":
        from . import floods, insar, ships, summary

        for name, mod in (("floods", floods), ("summary", summary), ("motion", insar), ("ships", ships)):
            print(f"{name}:")
            for k, p in mod.PRESETS.items():
                print(f"  {k:<20} {p['label']}")
        return
    if a.cmd == "events":
        from . import catalogue

        years = a.years.split(":") if a.years and ":" in a.years else a.years
        rows = catalogue.events(a.country, years, [float(v) for v in a.box.split(",")] if a.box else None, tuple(a.sources.split(",")), a.min_level, cache=a.cache)
        print(catalogue.table(rows, most=200))
        print("\n" + "\n".join(catalogue.CREDITS[k] for k in a.sources.split(",") if k in catalogue.CREDITS))
        return
    try:
        if a.cmd == "floods":
            from . import floods

            made = floods.make(event=a.event, before=a.before, after=a.after, polarisation=a.polarisation, method=a.method, change_db=a.change_db,
                               threshold_db=a.threshold_db if a.threshold_db == "auto" else float(a.threshold_db), speckle=a.speckle, speckle_size=a.speckle_size,
                               water_months=a.water_months, max_slope=a.max_slope, max_height=a.max_height, min_cells=a.min_cells, which=a.which, route=a.route, project=a.project, **_common(a))
        elif a.cmd == "summary":
            from . import summary

            made = summary.make(years=a.years, events=a.events if a.events == "all" else a.events.split(","), min_level=a.min_level, most=a.most, polarisation=a.polarisation,
                                route=a.route, project=a.project, **_common(a))
        elif a.cmd == "motion":
            from . import insar

            pts = [(q.split(":")[0], float(q.split(":")[1]), float(q.split(":")[2])) for q in a.points.split(";")] if a.points else None
            made = insar.make(source=a.source, frame=a.frame, years=a.years, pairs=a.pairs, points=pts, vmax=a.vmax, **_common(a))
        else:
            from . import ships

            made = ships.make(date=a.date, passes=a.passes, k=a.k, polarisation=a.polarisation, route=a.route, project=a.project, **_common(a))
    except (ValueError, RuntimeError) as ex:
        print(f"\nNot made: {ex}", file=sys.stderr)
        sys.exit(2)
    for k in ("poster", "gif", "video", "page", "json"):
        if k in made:
            print(f"{k}: {made[k]}")
    print(made["command"])


if __name__ == "__main__":
    main()
