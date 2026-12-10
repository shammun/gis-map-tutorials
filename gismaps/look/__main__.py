"""``python -m gismaps.look list | make | sheet``: the looks from a terminal.

    python -m gismaps.look list
    python -m gismaps.look make --variant whales_ocean_deep --outputs poster,gif,video
    python -m gismaps.look make --variant bay_of_bengal_paper_atlas --theme blueprint --chart waffle --outputs poster --full
    python -m gismaps.look make --variant sea_ice_nordic_light --look paper_atlas --outputs poster,gif     # another ready-made look
    python -m gismaps.look sheet --theme paper_atlas --out out        # the chart sheet and the icon sheet of a theme
"""
from __future__ import annotations

import argparse
import sys


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    from . import charts, icons, themes, variants

    if not argv or argv[0] in ("-h", "--help", "list"):
        print(__doc__)
        print("Themes:  ", ", ".join(themes.names()))
        print("Charts:  ", ", ".join(charts.names()))
        print("Icons:   ", ", ".join(icons.names()))
        print("Designs (--variant):")
        for k, v in variants.VARIANTS.items():
            print(f"  {k:<28} {v['explorer']:<11} {v['theme']:<16} {v.get('chart', ''):<11} {v.get('icon', ''):<11} "
                  f"other looks (--look): {', '.join(q['key'] for q in variants.looks(k)[1:])}")
        return 0
    if argv[0] == "sheet":
        ap = argparse.ArgumentParser(prog="python -m gismaps.look sheet")
        ap.add_argument("--theme", default=None)
        ap.add_argument("--out", default="out")
        a = ap.parse_args(argv[1:])
        from pathlib import Path

        import matplotlib

        matplotlib.use("Agg")
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        th = themes.get(a.theme)
        for name, fig in (("charts", charts.sheet(th)), ("icons", icons.sheet(th))):
            p = out / f"look_{name}_{th.name}.png"
            fig.savefig(p, facecolor=fig.get_facecolor())
            print(p)
        return 0
    if argv[0] != "make":
        print(f"STOP - the action is list, make or sheet (got {argv[0]!r})")
        return 2
    ap = argparse.ArgumentParser(prog="python -m gismaps.look make")
    ap.add_argument("--variant", required=True, help="a ready-made design: " + ", ".join(variants.names()))
    ap.add_argument("--look", default=None, help="another ready-made look of the same map, by its theme name (see list)")
    ap.add_argument("--workers", type=int, default=1, help="processes that render the film")
    for k in ("theme", "background", "palette", "chart", "icon", "orientation", "author", "stem"):
        ap.add_argument("--" + k, default=None)
    ap.add_argument("--no-author", action="store_true")
    ap.add_argument("--outputs", default="poster")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--out", default="out")
    a = ap.parse_args(argv[1:])
    ch = {k: getattr(a, k) for k in ("theme", "background", "palette", "chart", "icon", "orientation") if getattr(a, k) is not None}
    if a.no_author:
        ch["author"] = None
    elif a.author is not None:
        ch["author"] = a.author
    try:
        made = variants.make(a.variant, outputs=a.outputs, fast=not a.full, out_dir=a.out, stem=a.stem, look=a.look, workers=a.workers, **ch)
    except (ValueError, TypeError, OSError) as err:
        print("STOP -", err)
        return 2
    for k in ("poster", "video", "gif", "json"):
        if made.get(k):
            print(f"{k}: {made[k]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
