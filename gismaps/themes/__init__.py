"""gismaps.themes: "World in motion". Maps of things that change: where people live, how economies grow, how animals
travel, how the polar vortex breaks down, how the Arctic sea ice shrinks, where the Earth quakes.

    from gismaps import themes
    themes.TOPICS                                             # the topic names
    themes.presets("population")                              # the ready-made maps of a topic
    made = themes.make("population", preset="bangladesh", outputs=("poster", "video", "gif"), fast=True)
    made = themes.make("economy", indicator="electricity", region="africa", years="2000-2023")

The same from a terminal: ``python -m gismaps.themes <topic> list`` and ``python -m gismaps.themes <topic> make ...``.
Every topic draws with Python alone (numpy, matplotlib, ffmpeg) on open data that needs no key and no account.
"""
from __future__ import annotations

import importlib

TOPICS = ("population", "economy", "animals", "vortex", "seaice", "quakes")
_ALIAS = {"polarvortex": "vortex", "earthquakes": "quakes", "ice": "seaice", "animal": "animals", "people": "population",
          "economics": "economy", "indicators": "economy"}


def topic_name(topic: str) -> str:
    """The canonical name of a topic ("polar-vortex" -> "vortex")."""
    t = str(topic).strip().lower().replace("-", "").replace("_", "")
    t = _ALIAS.get(t, t)
    if t not in TOPICS:
        raise ValueError(f"topic must be one of {', '.join(TOPICS)} (got {topic!r})")
    return t


def module(topic: str):
    """The module of a topic (``gismaps.themes.population`` ...)."""
    return importlib.import_module(f"{__name__}.{topic_name(topic)}")


def presets(topic: str) -> dict:
    """The ready-made maps of a topic: {key: {"title", "blurb", "params"}}."""
    return module(topic).PRESETS


def parameters(topic: str) -> dict:
    """The choices of a topic: {name: {"default", "help", "choices" (if a fixed list)}}."""
    from . import core

    return {**module(topic).PARAMS, "author": core.AUTHOR_PARAM}


def clean(topic: str, params: dict) -> dict:
    """The full parameter set of a call: the topic's defaults, then the given values (an unknown name is an error)."""
    spec = parameters(topic)
    bad = [k for k in params if k not in spec]
    if bad:
        raise TypeError(f"{topic}: no parameter named {', '.join(bad)}; the parameters are {', '.join(spec)}")
    out = {k: v["default"] for k, v in spec.items()}
    for k, v in params.items():
        if v is None:
            continue
        d = spec[k]["default"]
        if isinstance(d, bool):
            v = v if isinstance(v, bool) else str(v).strip().lower() in ("1", "true", "yes", "on")
        elif isinstance(d, int):
            v = int(float(v))
        elif isinstance(d, float):
            v = float(v)
        elif isinstance(v, (tuple, list)):
            v = ",".join(str(q) for q in v)
        else:
            v = str(v).strip()
        if spec[k].get("choices") and not spec[k].get("free") and v not in spec[k]["choices"]:
            raise ValueError(f"{topic}: {k} must be one of {', '.join(str(c) for c in spec[k]['choices'])} (got {v!r})")
        out[k] = v
    return out


def build(topic: str, log=print, **params):
    """The scene of a topic with its data loaded (``scene.draw(position, path, scale)`` makes one frame)."""
    name = topic_name(topic)
    return _build(name, clean(name, params), log)


def _build(name: str, full: dict, log=print):
    """The scene from a full parameter set; the author is not the topic's business, it goes on the frame."""
    from . import core

    scene = module(name).build(log=log, **{k: v for k, v in full.items() if k != "author"})
    scene.author = core.author_name(full.get("author", core.AUTHOR))
    return scene


def make(topic: str, preset: str | None = None, outputs=("poster",), fast: bool = True, out_dir="out", stem: str | None = None,
         log=print, data: str = "recorded", **params) -> dict:
    """Make the poster, the video and the GIF of one map.

    ``preset``   a ready-made map of the topic (``presets(topic)``); parameters given beside it replace its own
    ``outputs``  any of "poster", "video", "gif"
    ``author``   the credit line "Map created by <name>" (default "Shammunul Islam"; None or "" = no line)
    ``theme``    a look of ``gismaps.look.themes.names()`` ("paper_atlas", "blueprint" ...), with ``chart=``, ``icon=``,
                 ``background=`` and ``palette=``: the map is then drawn by the Map Studio in that look. Without it
                 (the default) the topic keeps its own look. A map the studio has no scene for (the population change
                 map, world GDP, night lights, Antarctic sea ice, the earthquakes of Japan or of a circle) keeps its
                 own layout and takes the colours, ground and palette of a dark theme (``native_look.NATIVE_THEMES``)
    ``fast``     True: a small quick version (1280 x 720); False: full size (poster 3840 x 2160, video 1920 x 1080)
    ``data``     with a preset: "recorded" (default) = the years recorded on the site, for an exact copy; "latest" =
                 the same map up to the newest data on record when you run it. Without a preset the default years of
                 the topics that grow (sea ice, World Bank, night lights, earthquakes) already end at "latest"

    Returns dict(poster, video, gif, json, facts, scene, ...): the paths (``None`` where not asked for), the JSON
    record of the parameters, and the numbers printed on the frame."""
    from . import core

    name = topic_name(topic)
    if isinstance(outputs, str):
        outputs = [o.strip() for o in outputs.split(",") if o.strip()]
    outputs = ["video" if o in ("mp4", "movie") else o for o in outputs]
    if "timelapse" in outputs:                                   # the time-lapse: the film (one map, the periods in turn) and its GIF
        outputs = [o for o in outputs if o != "timelapse"] + [o for o in ("video", "gif") if o not in outputs]
    if not outputs or any(o not in core.OUTPUTS for o in outputs):
        raise ValueError(f"outputs are any of {', '.join(core.OUTPUTS)} (got {outputs!r})")
    if "author" in params and params["author"] is None:            # author=None: no credit line
        params = {**params, "author": ""}
    look = {k: params.pop(k) for k in ("theme", "chart", "icon", "background", "palette") if k in params}
    key, given = None, {k: v for k, v in params.items() if v is not None}
    if preset and str(preset).strip().lower() not in ("none", ""):
        key = str(preset).strip().lower()
        ps = presets(name)
        if key not in ps:
            raise ValueError(f"{name}: no ready-made map named {preset!r}; there are {', '.join(ps)}")
        given = {**ps[key]["params"], **given}
        if str(data).lower() == "latest" and "years" in ps[key]["params"] and "years" in parameters(name)                 and "latest" in str(parameters(name)["years"]["default"]):      # the same map, newest data
            given["years"] = core.latest_years(given["years"])
        elif str(data).lower() not in ("recorded", "latest"):
            raise ValueError(f'data is "latest" or "recorded" (got {data!r})')
    if look.get("theme") not in (None, "", "default"):             # a look was asked for
        from . import native_look

        if native_look.needs_native(name, given):                  # no studio scene: the own layout in the theme's colours
            theme = native_look.check(look["theme"])
            full = clean(name, given)
            plain = key if key and full == clean(name, presets(name)[key]["params"]) else None
            kept = {k: look[k] for k in ("theme", "palette", "background") if look.get(k) not in (None, "")}
            with native_look.active(theme, look.get("palette"), look.get("background")):
                scene = _build(name, full, log)
                return core.run(name, scene, full, outputs, out_dir, fast, plain,
                                stem or f"{name}_{key or 'map'}_{theme}", log, look=kept)
        from ..look import hooks          # the Map Studio draws it
        import datetime as _dt
        import re as _re

        if "latest" in str(given.get("years", "")).lower() or "now" in str(given.get("years", "")).lower():
            ys_ = _re.findall(r"\d{4}", str(given["years"]))          # (the studio reads numbers: "latest" = this year)
            given = {**given, "years": f"{ys_[0] if ys_ else 1979}-{_dt.date.today().year}"}

        return hooks.restyle("themes", name, outputs=tuple(outputs), fast=fast, out_dir=out_dir, stem=stem, log=log,
                             **look, **{k: v for k, v in given.items() if k != "author"},
                             **({"author": given["author"]} if "author" in given else {}))
    full = clean(name, given)
    plain = key if key and full == clean(name, presets(name)[key]["params"]) else None      # the preset, unchanged
    scene = _build(name, full, log)
    return core.run(name, scene, full, outputs, out_dir, fast, plain, stem or (f"{name}_{key}" if plain else None), log)
