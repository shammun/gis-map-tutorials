"""``python -m gismaps.themes <topic> list|make``: the "World in motion" maps from a terminal.

    python -m gismaps.themes list
    python -m gismaps.themes population list
    python -m gismaps.themes population make --preset bangladesh --outputs poster,gif,video --full
    python -m gismaps.themes economy make --indicator electricity --region africa --years 2000-2023 --outputs poster
"""
from __future__ import annotations

import argparse
import sys


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    from . import TOPICS, core, make, module, parameters, presets, topic_name

    if argv and argv[0] == "_frames":                      # a frame worker (see core.render_frames)
        core.worker(argv[1], int(argv[2]), int(argv[3]))
        return 0
    if not argv or argv[0] in ("-h", "--help", "list"):
        print(__doc__)
        print("Topics:")
        for t in TOPICS:
            m = module(t)
            print(f"  {t:<11} {m.TITLE}: {', '.join(m.PRESETS)}")
        return 0
    try:
        name = topic_name(argv[0])
    except ValueError as err:
        print("STOP -", err)
        return 2
    action = argv[1] if len(argv) > 1 else "list"
    m = module(name)
    if action == "list":
        print(f"{m.TITLE}\n{m.__doc__.strip().splitlines()[0]}\n")
        print("Ready-made maps (--preset):")
        for k, p in presets(name).items():
            print(f"  {k:<18} {p['title']}")
        print("\nChoices:")
        for k, p in parameters(name).items():
            ch = f" [{', '.join(str(c) for c in p['choices'])}]" if p.get("choices") else ""
            print(f"  --{k.replace('_', '-'):<16} {p['help']}{ch} (default: {p['default']!r})")
        extra = getattr(m, "listing", None)
        if extra:
            print()
            print(extra())
        print(f"\nExample: python -m gismaps.themes {name} make --preset {next(iter(presets(name)))} --outputs poster,gif,video")
        return 0
    if action != "make":
        print(f"STOP - the action is list or make (got {action!r})")
        return 2
    ap = argparse.ArgumentParser(prog=f"python -m gismaps.themes {name} make", description=m.TITLE)
    ap.add_argument("--preset", default=None, help="a ready-made map: " + ", ".join(presets(name)))
    for k, p in parameters(name).items():
        ap.add_argument("--" + k.replace("_", "-"), dest=k, default=None, help=p["help"].replace("%", "%%") + f" (default: {p['default']!r})")
    ap.add_argument("--no-author", action="store_true", help='no credit line "Map created by ..." on the frames')
    for k in ("theme", "chart", "icon", "background", "palette"):
        ap.add_argument("--" + k, default=None, help=f"a look from gismaps.look ({k}); see python -m gismaps.look list")
    ap.add_argument("--data", default="recorded", choices=("recorded", "latest"),
                    help='with --preset: "recorded" = the years recorded on the site (exact copy), "latest" = up to the newest data')
    ap.add_argument("--outputs", default="poster", help="poster, video, gif (several joined by commas)")
    ap.add_argument("--full", action="store_true", help="full size: poster 3840 x 2160, video 1920 x 1080 (slower)")
    ap.add_argument("--out", default="out", help="the output folder")
    ap.add_argument("--stem", default=None, help="the file name without its ending")
    a = ap.parse_args(argv[2:])
    given = {k: getattr(a, k) for k in parameters(name) if getattr(a, k) is not None}
    if a.no_author:
        given["author"] = ""
    given.update({k: getattr(a, k) for k in ("theme", "chart", "icon", "background", "palette") if getattr(a, k) is not None})
    try:
        made = make(name, preset=a.preset, outputs=a.outputs, fast=not a.full, out_dir=a.out, stem=a.stem, data=a.data, **given)
    except (ValueError, TypeError, OSError) as err:
        print("STOP -", err)
        return 2
    if (made.get("facts") or {}).get("data_version"):
        print("data:", made["facts"]["data_version"])
    for k in ("poster", "video", "gif", "json"):
        if made[k]:
            print(f"{k}: {made[k]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
