"""gismaps.look.studio: the Map Studio. One call for any map, in any look.

    from gismaps import studio
    studio.options()                                  # the explorers
    studio.options("cyclones")                        # what can be chosen for one of them
    print(studio.code(explorer="cyclones", area="bay_of_bengal", theme="paper_atlas", chart="ridgeline")["python"])
    made = studio.studio(explorer="cyclones", area="bay_of_bengal", years="1980-2025", theme="paper_atlas",
                         chart="ridgeline", outputs=("poster", "gif", "video"))

From a terminal: ``python -m gismaps.studio options``, ``python -m gismaps.studio code --explorer ...`` and
``python -m gismaps.studio make --explorer cyclones --area bay_of_bengal --theme paper_atlas --outputs poster,gif,video``.

A theme is a bundle (ground, colours, fonts, frame). ``background=`` and ``palette=`` replace two parts of the bundle;
``chart=`` and ``icon=`` choose the side chart and the icon. Only what fits the chosen explorer is accepted: a chart
that the data cannot fill, or a choice the explorer does not have, stops with a plain message before anything is drawn.

The explorers of other parts of the repository (forecast, buildings, lens maps, glass stack, river epochs, track glow,
storm block) keep their own look; ``studio`` passes the call on to them (``NATIVE``) and says so.
"""
from __future__ import annotations

import sys

from . import charts as CH
from . import icons as IC
from . import mapkit as MK
from . import themes as T

AUTHOR = MK.AUTHOR
ORIENTATIONS = ("landscape", "portrait")
OUTPUTS = ("poster", "gif", "video")
#: the general words of the studio -> the explorer's own choice
ALIAS = {
    "animals": {"dataset": "dataset", "years": "years"},
    "cyclones": {"area": "area", "years": "years"},
    "storm": {"dataset": "name", "years": "year"},
    "population": {"area": "country", "years": "years"},
    "economy": {"dataset": "indicator", "area": "region", "years": "years"},
    "vortex": {"years": "winter"},
    "quakes": {"area": "region", "years": "years"},
    "air": {"years": "years"},
    "river": {"years": "years"},
    "pressure": {"years": "hours"},
    "sea_ice": {"dataset": "month", "years": "years"},
}
_WORDS = {"place": "area", "region": "area", "variables": "dataset", "variable": "dataset", "dates": "years", "date": "years"}
#: explorers that keep their own look: name -> (module, function, {studio word: their argument}, command line, what it is)
NATIVE = {
    "forecast": ("gismaps.forecast", "make_forecast", {"area": "country"}, 'python -m gismaps.forecast make --country "{area}"',
                 "The newest five-day forecast of a country (GFS, AIFS)."),
    "buildings": ("gismaps.buildings", "make", {"area": "place", "dataset": "variable"},
                  'python -m gismaps.buildings make --place "{area}" --variable {dataset}', "The buildings of a city in 2-D and 3-D."),
    "river_epochs": ("gismaps.rivers", "make_river", {"dataset": "river", "area": "country", "years": "years"},
                     'python -m gismaps.rivers make --river "{dataset}" --country "{area}"', "Any river's water, year after year, from Sentinel-2."),
    "track_glow": ("gismaps.tracks", "make", {"dataset": "dataset", "area": "region", "years": "years"},
                   "python -m gismaps.tracks make --dataset {dataset} --region {area}", "Tracks as lines of light (cyclones, drifters, floats, air)."),
    "storm_block": ("gismaps.storms", "make_storm", {"dataset": "storm"}, 'python -m gismaps.storms make --storm "{dataset}"',
                    "A storm on a 3-D block of relief, hour by hour (ERA5)."),
    "glass_stack": ("gismaps.glass", "make_stack", {"area": "region"}, 'python -m gismaps.glass make --region "{area}"',
                    "A globe with glass panes of forecast fields."),
    "city_lens": ("gismaps.lens", "make_city", {"area": "place"}, 'python -m gismaps.lens city --place "{area}"',
                  "Lens maps of any city from OpenStreetMap."),
}


def _scenes():
    from . import scenes

    return scenes.SCENES


def explorers() -> list[str]:
    """The explorers the studio draws itself, in any theme."""
    return list(_scenes())


def options(explorer: str | None = None) -> dict:
    """What can be chosen.

    Parameters
    ----------
    explorer : str, optional
        None: the list of explorers. A name: everything that is valid for that explorer.

    Returns
    -------
    dict
        Without ``explorer``: ``{"explorers": {name: what it is}, "native": {name: what it is}, "themes": [...]}``.
        With one: ``{"explorer", "says", "choices": {name: {"default", "help", "choices"?}}, "alias": {general word:
        choice}, "themes", "backgrounds", "palettes", "charts", "default_chart", "icons", "default_icon",
        "orientations", "outputs"}``.
    """
    sc = _scenes()
    if explorer is None:
        return dict(explorers={k: c.says for k, c in sc.items()}, native={k: v[4] for k, v in NATIVE.items()}, themes=T.names())
    key = _key(explorer)
    if key in NATIVE:
        mod, fn, amap, cli, says = NATIVE[key]
        return dict(explorer=key, says=says, native=True, call=f"{mod}.{fn}", alias=amap, cli=cli, themes=[], backgrounds=[], palettes=[],
                    charts=[], icons=[], orientations=[], outputs=list(OUTPUTS),
                    note="This explorer keeps its own look: theme, background, palette, chart and icon do not apply.")
    c = sc[key]
    return dict(explorer=key, says=c.says, native=False,
                choices={k: {kk: (list(vv) if isinstance(vv, tuple) else vv) for kk, vv in v.items()} for k, v in c.PARAMS.items()},
                alias=dict(ALIAS.get(key, {})), themes=T.names(), backgrounds=["theme", *T.BACKGROUNDS], palettes=["theme", *T.PALETTES],
                charts=[*c.charts, "none"], default_chart=c.default_chart, icons=["auto", *c.icons, "none"], default_icon=c.default_icon or getattr(c, "icon_rule", None) or "none",
                orientations=list(ORIENTATIONS), outputs=list(OUTPUTS))


def _key(explorer) -> str:
    key = str(explorer or "").strip().lower().replace("-", "_").replace(" ", "_")
    if key not in _scenes() and key not in NATIVE:
        raise ValueError(f"no explorer named {explorer!r}; choose one of {', '.join([*_scenes(), *NATIVE])}")
    return key


def validate(explorer, **choices) -> dict:
    """Check a set of choices without loading any data, and return them in full, with the explorer's own words.

    Raises ``ValueError`` with a plain message when a choice does not exist or does not fit the explorer.

    Returns
    -------
    dict
        ``{"explorer", "params": {the explorer's choices}, "theme", "background", "palette", "chart", "icon",
        "orientation", "outputs", "author"}``.
    """
    key = _key(explorer)
    ch = {_WORDS.get(k, k): v for k, v in choices.items() if v is not None}
    outputs = ch.pop("outputs", ("poster",))
    if isinstance(outputs, str):
        outputs = [o.strip() for o in outputs.split(",") if o.strip()]
    outputs = ["video" if o in ("mp4", "movie", "film") else o for o in outputs]
    if not outputs or any(o not in OUTPUTS for o in outputs):
        raise ValueError(f"outputs are any of {', '.join(OUTPUTS)} (got {outputs!r})")
    author = ch.pop("author", AUTHOR)
    look = {k: ch.pop(k, None) for k in ("theme", "background", "palette", "chart", "icon", "orientation")}
    if key in NATIVE:
        used = [k for k, v in look.items() if v not in (None, "", "theme", "auto", "default", "landscape")]
        if used:
            raise ValueError(f"{key} keeps its own look: {', '.join(used)} cannot be chosen here. The studio's own explorers "
                             f"({', '.join(_scenes())}) take every look.")
        amap = NATIVE[key][2]
        bad = [k for k in ch if k not in amap and k not in ("fast", "out_dir")]
        if bad:
            raise ValueError(f"{key}: {', '.join(bad)} cannot be chosen through the studio; it takes {', '.join(amap)}")
        return dict(explorer=key, native=True, params={amap[k]: v for k, v in ch.items() if k in amap}, outputs=list(outputs), author=author)
    c = _scenes()[key]
    amap = ALIAS.get(key, {})
    params = {}
    for k, v in ch.items():
        name = k if k in c.PARAMS else amap.get(k)
        if name is None:
            fits = sorted({*c.PARAMS, *amap})
            raise ValueError(f"{key} has no choice named {k!r}; it takes {', '.join(fits) or 'no choices'}")
        spec = c.PARAMS[name]
        if spec.get("choices"):
            opts = [str(o).lower() for o in spec["choices"]]
            if str(v).lower() not in opts:
                raise ValueError(f"{key}: {name} must be one of {', '.join(str(o) for o in spec['choices'])} (got {v!r})")
            v = spec["choices"][opts.index(str(v).lower())]
        elif isinstance(spec["default"], (int, float)) and not isinstance(spec["default"], bool):
            try:
                v = type(spec["default"])(float(v))
            except (TypeError, ValueError):
                raise ValueError(f"{key}: {name} must be a number (got {v!r})") from None
        params[name] = v
    theme = T.get(look["theme"]).name                           # raises on an unknown theme
    bg = look["background"] or "theme"
    pal = look["palette"] or "theme"
    T.get(theme, background=bg, palette=pal)
    chart = c.default_chart if look["chart"] in (None, "", "auto") else str(look["chart"]).lower()
    if chart not in (*c.charts, "none"):
        if chart in CH.KINDS:
            raise ValueError(f"the chart {chart!r} does not fit {key}: its data cannot fill it. Choose one of {', '.join(c.charts)} or none")
        raise ValueError(f"no chart named {chart!r}; for {key} choose one of {', '.join(c.charts)} or none")
    icon = "auto" if look["icon"] in (None, "", "auto") else str(look["icon"]).lower()
    if icon not in ("auto", "none"):
        icon = IC.name_of(icon)
        if c.icons and icon not in c.icons:
            raise ValueError(f"the icon {icon!r} does not fit {key}; choose one of {', '.join(c.icons)}, auto or none")
    orient = (look["orientation"] or "landscape").lower()
    if orient not in ORIENTATIONS:
        raise ValueError(f"orientation is landscape or portrait (got {orient!r})")
    return dict(explorer=key, native=False, params=params, theme=theme, background=bg, palette=pal, chart=chart, icon=icon,
                orientation=orient, outputs=list(outputs), author=author)


def _lit(v) -> str:
    if isinstance(v, (list, tuple)):
        return "(" + ", ".join(_lit(q) for q in v) + ("," if len(v) == 1 else "") + ")"
    if isinstance(v, str):
        import json

        return json.dumps(v, ensure_ascii=False)                  # double quotes, as a Python string
    return repr(v)


def code(explorer, fast: bool = True, out_dir: str = "out", **choices) -> dict:
    """The exact Python call and the one-line command for a set of choices.

    Returns
    -------
    dict
        ``{"python": the snippet, "cli": the command, "lines": [(name, text of that line)], "choices": the checked
        choices}``. ``lines`` names each line by the choice it holds, so a page can mark the lines that changed.
    """
    v = validate(explorer, **choices)
    key = v["explorer"]
    args: list[tuple[str, object]] = [("explorer", key)]
    back = {own: word for word, own in NATIVE[key][2].items()} if v["native"] else {}
    params = v["params"]
    if not v["native"]:                                           # every choice of the explorer is written out, defaults too
        params = {name: params.get(name, spec["default"]) for name, spec in _scenes()[key].PARAMS.items()}
    for name, val in params.items():
        args.append((back.get(name, name), val))                 # (an explorer with its own look is called by the general words)
    if not v["native"]:
        args.append(("theme", v["theme"]))
        if v["background"] != "theme":
            args.append(("background", v["background"]))
        if v["palette"] != "theme":
            args.append(("palette", v["palette"]))
        args += [("chart", v["chart"]), ("icon", v["icon"])]
        if v["orientation"] != "landscape":
            args.append(("orientation", v["orientation"]))
    args.append(("outputs", tuple(v["outputs"])))
    if v["author"] != AUTHOR:
        args.append(("author", v["author"]))
    if not fast:
        args.append(("fast", False))
    if out_dir != "out":
        args.append(("out_dir", out_dir))
    lines = [("import", "from gismaps import studio"), ("blank", ""), ("open", "made = studio.studio(")]
    lines += [(n, f"    {n}={_lit(val)},") for n, val in args]
    lines += [("close", ")"), ("show", 'print(made["poster"] or made["video"] or made["gif"])')]
    cli = ["python -m gismaps.studio make"]
    if v["native"]:                                               # the explorer's own command
        words = {"area": "", "dataset": "", "years": "", **{n: val for n, val in args}}
        cli = [NATIVE[key][3].format(**words)]
        args_cli = [a for a in args if a[0] in ("outputs",)]
    else:
        args_cli = args
    for n, val in args_cli:
        flag = "--" + n.replace("_", "-")
        if n == "outputs":
            cli.append(f"{flag} {','.join(val)}")
        elif n == "fast":
            cli.append("--full")
        elif n == "author" and not val:
            cli.append("--no-author")
        else:
            s = str(val)
            cli.append(f'{flag} "{s}"' if (" " in s or not s) else f"{flag} {s}")
    return dict(python="\n".join(t for _, t in lines), cli=" ".join(cli), lines=lines, choices=v)


def studio(explorer, dataset=None, area=None, years=None, theme=None, background=None, palette=None, chart=None, icon=None,
           outputs=("poster",), orientation="landscape", author=AUTHOR, fast: bool = True, out_dir="out", stem: str | None = None,
           log=print, workers: int = 1, **more) -> dict:
    """Make a map: choose the explorer, its data, the look, the chart, the icon and the outputs.

    Parameters
    ----------
    explorer : str
        One of ``explorers()`` (drawn by the studio in any theme) or of ``NATIVE`` (passed on, own look).
    dataset, area, years : optional
        The general words for "which data", "where" and "when". Each explorer maps them to its own choices
        (``options(explorer)["alias"]``); a word the explorer does not have is refused. ``place``, ``variables`` and
        ``dates`` are accepted as other words for ``area``, ``dataset`` and ``years``.
    theme : str
        A look (``gismaps.look.themes.names()``); None = the default dark look.
    background, palette : str, optional
        Replace the theme's kind of ground (``themes.BACKGROUNDS``) or its data colours (``themes.PALETTES``).
    chart : str
        The side chart: one of the explorer's charts, "none", or None for its usual one.
    icon : str
        "auto" (the explorer's own), an icon name that fits, or "none".
    outputs : sequence of str
        Any of "poster", "gif", "video".
    orientation : {"landscape", "portrait"}
    author : str or None
        The name in "Map created by <name>"; None or "" = no line.
    fast : bool
        True: quick small versions; False: full size (poster 3840 x 2160, film 1920 x 1080 at 30 frames a second).
    out_dir, stem : where the files go and their name without ending
    workers : int
        Processes that render the film (1 is right for a notebook; 4 is faster on a computer with several cores).
    **more
        The explorer's own choices by their own names (``options(explorer)["choices"]``).

    Returns
    -------
    dict
        ``poster``, ``video``, ``gif``, ``json`` (paths; None where not asked for), ``facts``, ``code`` (the Python
        call and the command that make this map again) and ``scene``.
    """
    ch = dict(dataset=dataset, area=area, years=years, theme=theme, background=background, palette=palette, chart=chart, icon=icon,
              orientation=orientation, outputs=outputs, **more)
    ch = {k: v for k, v in ch.items() if v is not None}
    if author != AUTHOR:
        ch["author"] = author or ""
    v = validate(explorer, **ch)
    made_code = code(explorer, fast=fast, **ch)
    if v["native"]:
        import importlib

        mod, fn = NATIVE[v["explorer"]][:2]
        try:
            f = getattr(importlib.import_module(mod), fn)
        except ImportError as err:
            raise ValueError(f"{v['explorer']} needs the module {mod}, which is not installed here ({err})") from err
        log(f"{v['explorer']} keeps its own look; calling {mod}.{fn}")
        return f(**v["params"], outputs=tuple(v["outputs"]), out_dir=out_dir, author=v["author"])
    from . import render, scenes

    sc = _scene(v, log)
    first = next((v["params"][k] for k in _scenes()[v["explorer"]].PARAMS if k in v["params"]), "")
    name = stem or "_".join(str(q).lower().replace(" ", "_") for q in ("studio", v["explorer"], first, v["theme"]) if str(q))
    made = render.make(sc, out_dir, name, v["outputs"], fast, log, record=dict(command=made_code["cli"], python=made_code["python"]),
                       workers=workers, spec={k: q for k, q in v.items() if k != "outputs"})
    made["code"] = made_code
    return made


def _scene(v: dict, log=print):
    """The scene of a set of checked choices (``validate``)."""
    from . import scenes

    return scenes.scene(v["explorer"], theme=v["theme"], background=v["background"], palette=v["palette"], chart=v["chart"], icon=v["icon"],
                        orientation=v["orientation"], author=v["author"], log=log, **v["params"])


def scene(explorer, log=None, **choices):
    """The scene of a set of choices, with its data loaded but nothing written: ``scene.frame(t)`` draws the picture at
    film position ``t`` (0..1) and ``scene.frame(t).image()`` gives it as an array. Takes the same choices as ``studio``."""
    v = validate(explorer, **choices)
    if v["native"]:
        raise ValueError(f"{v['explorer']} keeps its own look and has no studio scene")
    return _scene(v, log or (lambda *a: None))


def main(argv=None) -> int:
    """``python -m gismaps.studio options [explorer] | code ... | make ...``."""
    import argparse
    import json

    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "_part":                           # a film worker (see render.film_workers)
        from . import render

        spec, i, n, path, fps, scale = json.loads(argv[1]), int(argv[2]), int(argv[3]), argv[4], int(argv[5]), float(argv[6])
        render.film(_scene(spec, log=lambda *a: None), path, fps=fps, scale=scale, part=(i, n), log=None)
        return 0
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    action, rest = argv[0], argv[1:]
    if action == "options":
        o = options(rest[0] if rest else None)
        if not rest:
            print("Explorers of the studio (any theme):")
            for k, s in o["explorers"].items():
                print(f"  {k:<12} {s}")
            print("Explorers that keep their own look (passed on):")
            for k, s in o["native"].items():
                print(f"  {k:<12} {s}")
            print("Themes:", ", ".join(o["themes"]))
        else:
            print(json.dumps(o, indent=1, ensure_ascii=False))
        return 0
    if action not in ("make", "code"):
        print(f"STOP - the action is options, code or make (got {action!r})")
        return 2
    ap = argparse.ArgumentParser(prog=f"python -m gismaps.studio {action}")
    ap.add_argument("--explorer", required=True)
    for k in ("dataset", "area", "place", "years", "theme", "background", "palette", "chart", "icon", "orientation", "author", "stem"):
        ap.add_argument("--" + k, default=None)
    ap.add_argument("--outputs", default="poster")
    ap.add_argument("--no-author", action="store_true")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", "--out-dir", dest="out", default="out")
    a, extra = ap.parse_known_args(rest)
    more = {}
    i = 0
    while i < len(extra):                                     # the explorer's own choices: --name value
        if not extra[i].startswith("--") or i + 1 >= len(extra):
            print(f"STOP - could not read {extra[i]!r}")
            return 2
        more[extra[i][2:].replace("-", "_")] = extra[i + 1]
        i += 2
    ch = {k: getattr(a, k) for k in ("dataset", "area", "years", "theme", "background", "palette", "chart", "icon", "orientation")
          if getattr(a, k) is not None}
    if a.place and "area" not in ch:
        ch["area"] = a.place
    ch.update(more)
    if a.no_author:
        ch["author"] = ""
    elif a.author is not None:
        ch["author"] = a.author
    try:
        if action == "code":
            c = code(a.explorer, fast=not a.full, outputs=a.outputs, **ch)
            print(c["python"], "\n\n" + c["cli"], sep="")
            return 0
        author = ch.pop("author", AUTHOR)
        made = studio(a.explorer, outputs=a.outputs, fast=not a.full, out_dir=a.out, stem=a.stem, author=author, workers=a.workers, **ch)
    except (ValueError, TypeError, OSError) as err:
        print("STOP -", err)
        return 2
    for k in ("poster", "video", "gif", "json"):
        if isinstance(made, dict) and made.get(k):
            print(f"{k}: {made[k]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
