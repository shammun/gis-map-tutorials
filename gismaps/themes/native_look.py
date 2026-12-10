"""gismaps.themes.native_look: a dark theme of the look kit on a map the Map Studio cannot draw.

Most ready-made "World in motion" maps can be drawn again by the Map Studio (``gismaps.look``) in any of its themes.
A few cannot, because the studio has no scene for them: the change map of population, the world GDP map, the night
lights, the Antarctic sea ice, the earthquakes of Japan and of a circle around a point. For those the topic keeps its
own layout (the same map, the same numbers, the same furniture) and only its colours change: the ground, land,
coast, type and accent of the theme, its background (gradient, grid, vignette ...) and its sequential palette as the
glow of the data.

The glow maps of these topics add light on a dark ground, so only the dark themes of the kit read well on them:
``NATIVE_THEMES``. A light theme is refused with a clear message.

    from gismaps import themes
    made = themes.make("quakes", preset="japan", theme="ocean_deep", outputs=("poster",))

How it works, step by step:

1. ``colours(theme)`` turns the theme into the colours of the topic's own roles (frame ground, map ground, land,
   coast, type, muted type, accent) and maps every fixed colour the topic code uses (``ROLE``) onto them.
2. ``active(theme)`` (a context manager) puts those colours in place for the time of one call: the colour constants of
   ``gismaps.styles.common``, the default arguments of the drawing functions, and the background of the frame. It
   also sets ``GISMAPS_NATIVE_LOOK`` so the frame workers of a film use the same look. Everything is put back after.
3. Inside the topic code a fixed colour is written ``col("#0c1a33")``: the colour itself when no look is active, the
   theme's colour when one is.
"""
from __future__ import annotations

import contextlib
import os

#: the dark themes of the look kit that read well on the glow maps of the topics
NATIVE_THEMES = ("ocean_deep", "chalkboard", "blueprint", "night_satellite", "classic_dark", "risograph_dark")
#: dark-ground versions of light looks of the kit, for the glow maps: name -> (the look it comes from, its changes)
DARK_VERSIONS = {
    "risograph_dark": ("risograph", dict(mood="dark", bg="#1d2147", bg2="#121633", bg_kind="halftone", sea=None, land="#2a2f5c",
                                         coast="#ffd23f", border="#8d93c9", graticule="#3a4078", ink="#fdf6e3", muted="#b8bce0",
                                         accent="#ff4d6d", accent2="#ffd23f", palette="plum")),
}
ENV = "GISMAPS_NATIVE_LOOK"

#: the active colour map: fixed colour of the topic code (lower case hex) -> colour of the theme
_ACTIVE: dict[str, str] = {}
_THEME = {"name": None}

#: the role of every fixed colour of the topic code
ROLE = {
    # frame and map grounds
    "#0b1020": "bg", "#111a30": "sea", "#0c1a33": "sea", "#141c33": "mid", "#1c2742": "land", "#27314d": "land",
    "#2b3350": "nodata",
    # lines, rules and quiet type
    "#2a3556": "rule", "#6c7da8": "coast", "#aab4cc": "coast", "#dfe6f5": "border", "#9aa3b8": "muted", "#7f89a3": "muted",
    "#b9c2d6": "label", "#c9d2e6": "label", "#c9c3b4": "label", "#d9d4c7": "label",
    # type and accents
    "#f1ede4": "ink", "#f2b33d": "accent", "#6fc3ff": "accent2", "#8f7a4a": "projected",
    # the glow of the data, dark to bright (population/lights and earthquakes)
    "#1a1020": "g0", "#7a2a12": "g1", "#d9631c": "g2", "#f6b243": "g3", "#fff3c9": "g4",
    "#2a0f14": "g0", "#8a1f1a": "g1", "#e0531f": "g2", "#f8b84a": "g3", "#fff6d6": "g4",
}


def col(hex_colour: str) -> str:
    """A fixed colour of the topic code, or the theme's colour for its role while a native look is active."""
    return _ACTIVE.get(hex_colour.lower(), hex_colour) if _ACTIVE else hex_colour


def check(theme: str) -> str:
    """The theme name if it can be used natively, else a ValueError that says which can."""
    from ..look import themes as LT

    key = str(theme).strip().lower().replace(" ", "_").replace("-", "_")
    if key not in LT.names() and key not in DARK_VERSIONS:
        raise ValueError(f"no theme named {theme!r}; the themes are {', '.join([*LT.names(), *DARK_VERSIONS])}")
    if key not in NATIVE_THEMES:
        raise ValueError(f"this map is drawn in its own layout (the Map Studio has no scene for it) and its glow of light "
                         f"needs a dark ground: theme can be one of {', '.join(NATIVE_THEMES)} (got {theme!r})")
    return key


def colours(theme: str, palette: str | None = None, background: str | None = None) -> dict:
    """The colours of every role for one theme (``palette`` and ``background`` replace the theme's own)."""
    from ..look import themes as LT

    key = check(theme)
    if key in DARK_VERSIONS:                                  # a light look of the kit on a dark ground
        from dataclasses import replace

        base, changes = DARK_VERSIONS[key]
        th = LT.get(replace(LT.get(base), name=key, title=key.replace("_", " ").capitalize(), **changes),
                    palette=palette, background=background)
    else:
        th = LT.get(key, palette=palette, background=background)
    sea = th.sea or LT.mix(th.bg, th.bg2, 0.5)
    stops = list(reversed(LT.PALETTES[th.palette]))            # dark to light: on a dark ground high values are bright
    n = len(stops) - 1
    glow = [stops[round(i * n / 4)] for i in range(5)]
    glow[0] = LT.mix(sea, glow[0], 0.35)                          # the lowest value sits close to the ground
    role = dict(bg=th.bg, sea=sea, mid=LT.mix(sea, th.land, 0.5), land=th.land, nodata=LT.mix(th.land, th.muted, 0.25),
                rule=LT.mix(th.bg, th.muted, 0.35), coast=th.coast, border=LT.mix(th.coast, th.ink, 0.45), muted=th.muted,
                label=LT.mix(th.ink, th.muted, 0.45), ink=th.ink, accent=th.accent, accent2=th.accent2,
                projected=LT.mix(th.accent, th.muted, 0.55), g0=glow[0], g1=glow[1], g2=glow[2], g3=glow[3], g4=glow[4])
    return dict(theme=th, role=role, map={k: role[r] for k, r in ROLE.items()})


def _functions():
    """The drawing functions whose default arguments carry fixed colours."""
    import inspect

    from ..styles import common as C
    from . import core

    mods = [C, core]
    for name in ("population", "economy", "lights", "seaice", "quakes"):
        with contextlib.suppress(Exception):
            mods.append(__import__(f"{__package__}.{name}", fromlist=[name]))
    seen = []
    for m in mods:
        for obj in vars(m).values():
            if inspect.isfunction(obj) and obj.__module__ == m.__name__ and obj.__defaults__:
                seen.append(obj)
            elif inspect.isclass(obj) and obj.__module__ == m.__name__:
                seen += [f for f in vars(obj).values() if inspect.isfunction(f) and f.__defaults__]
    return seen


@contextlib.contextmanager
def active(theme: str | None, palette: str | None = None, background: str | None = None):
    """Draw with the colours of ``theme`` inside the block (nothing changes when ``theme`` is None)."""
    if not theme:
        yield None
        return
    import numpy as np

    from ..look import themes as LT
    from ..styles import common as C

    spec = colours(theme, palette, background)
    role, th = spec["role"], spec["theme"]
    saved_const = {k: getattr(C, k) for k in ("BG", "PANEL", "LAND", "COAST", "INK", "MUTED", "AMBER")}
    saved_defaults, saved_canvas, saved_env = [], C.canvas, os.environ.get(ENV)
    try:
        _ACTIVE.clear()
        _ACTIVE.update(spec["map"])
        _THEME["name"] = th.name
        C.BG, C.PANEL, C.LAND, C.COAST = role["bg"], role["sea"], role["land"], role["coast"]
        C.INK, C.MUTED, C.AMBER = role["ink"], role["muted"], role["accent"]
        for f in _functions():
            new = tuple(_ACTIVE.get(d.lower(), d) if isinstance(d, str) and d.startswith("#") else d for d in f.__defaults__)
            if new != f.__defaults__:
                saved_defaults.append((f, f.__defaults__))
                f.__defaults__ = new
        ground = {}

        def canvas(w, h, bg=None, scale: float = 1.0):
            fig, ax = saved_canvas(w, h, role["bg"] if bg is None else bg, scale)
            if (w, h) not in ground:                              # the theme's ground (gradient, grid, vignette ...)
                ground[(w, h)] = LT.background(th, int(w), int(h))
            ax.imshow(np.clip(ground[(w, h)], 0, 1), extent=(0, w, h, 0), zorder=-10, aspect="auto", interpolation="bilinear")
            ax.set_xlim(0, w)
            ax.set_ylim(h, 0)
            return fig, ax

        C.canvas = canvas
        os.environ[ENV] = ",".join([th.name, palette or "", background or ""])
        yield spec
    finally:
        for k, v in saved_const.items():
            setattr(C, k, v)
        for f, d in saved_defaults:
            f.__defaults__ = d
        C.canvas = saved_canvas
        _ACTIVE.clear()
        _THEME["name"] = None
        if saved_env is None:
            os.environ.pop(ENV, None)
        else:
            os.environ[ENV] = saved_env


def from_env():
    """The look the parent process asked for (frame workers): a context manager, empty when none."""
    v = os.environ.get(ENV, "")
    if not v:
        return active(None)
    name, pal, bg = (v.split(",") + ["", ""])[:3]
    return active(name, pal or None, bg or None)


def needs_native(topic: str, params: dict) -> bool:
    """True when the Map Studio cannot draw this map (so a theme is applied to the topic's own layout)."""
    from ..look import hooks

    if topic == "population" and str(params.get("view", "relief")) == "change":
        return True
    if topic == "quakes" and str(params.get("point") or "").strip():
        return True
    if topic in ("lights",):
        return True
    try:
        hooks.translate("themes", topic, **{k: v for k, v in params.items() if k != "author"})
    except ValueError:
        return True
    return False
